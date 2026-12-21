"""Language layer: turn speech-like text into graph symptoms, and graph text into
the user's language.

The language model never diagnoses. It may only pick symptom ids that exist in
the graph; anything else it returns is dropped. Each step falls back to the next
provider, and the last fallback needs no network at all.
"""

import json
import logging
import re
import time
import unicodedata
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from typing import Literal

import anthropic
import httpx
from pydantic import BaseModel, ValidationError

from ustaad.config import Settings
from ustaad.knowledge import load_translations
from ustaad.models import Knowledge, Text

log = logging.getLogger(__name__)

LANGUAGES = {
    "en": "English",
    "hi": "हिन्दी",
    "ta": "தமிழ்",
    "te": "తెలుగు",
    "kn": "ಕನ್ನಡ",
    "ml": "മലയാളം",
    "mr": "मराठी",
    "bn": "বাংলা",
    "gu": "ગુજરાતી",
    "pa": "ਪੰਜਾਬੀ",
    "od": "ଓଡ଼ିଆ",
}
ENGLISH_NAMES = {
    "en": "English",
    "hi": "Hindi",
    "ta": "Tamil",
    "te": "Telugu",
    "kn": "Kannada",
    "ml": "Malayalam",
    "mr": "Marathi",
    "bn": "Bengali",
    "gu": "Gujarati",
    "pa": "Punjabi",
    "od": "Odia",
}

TAMIL_SIGNS = "".join(map(chr, range(0x0BBE, 0x0BCE)))
DTC_PATTERN = re.compile(r"\b[PCBU][0-3][0-9A-F]{3}\b", re.IGNORECASE | re.ASCII)
SARVAM_URL = "https://api.sarvam.ai"
TIMEOUT = 20.0
CACHE_LIMIT = 20_000
REST_SECONDS = 60
"""After a failed translation the providers of that language are left alone this long."""

PROVIDER_ERRORS = (
    anthropic.AnthropicError,
    httpx.HTTPError,
    ValidationError,
    ValueError,
    KeyError,
    IndexError,
    TypeError,
)


class Understanding(BaseModel):
    symptoms: list[str]
    dtcs: list[str]
    source: Literal["claude", "muse", "offline"]


class SymptomPick(BaseModel):
    symptom_ids: list[str]


class Translations(BaseModel):
    translations: list[str]


# --- offline matcher ---------------------------------------------------------


def _normalise(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    # Spelling variants in Devanagari: drop the nukta, treat chandrabindu as anusvara.
    text = text.replace("\u093c", "").replace("\u0901", "\u0902").replace("’", "'")
    return re.sub(r"[\s\-]+", " ", unicodedata.normalize("NFC", text))


NEGATIVE = r"(?:not|no|never|without|none|\w+n't)"
FILLER = r"(?:a|any|the|this|have|has|had|see|seen|get|got|hear|feel|notice|on|of|sign|signs)"
DENIED = re.compile(rf"(?:^|[^\w']){NEGATIVE}(?: {FILLER}){{0,4}} $", re.ASCII)
"""Text that ends like this takes back the English words after it: "there is no ...". """


def _english(phrase: str) -> re.Pattern[str]:
    """Short phrases must match in full ("ac" is not in "back"). Longer ones match as a
    prefix, so that "vibrat" finds "vibrates" and "vibration". "a ~ b" allows up to three
    words between a and b, in the same sentence and without a "not" between them."""
    space = r"[^\w.!?;]+"
    gap = rf"\w*{space}(?:(?!{NEGATIVE}\b)[\w']+{space}){{0,3}}"
    parts = [re.escape(part) for part in phrase.split(" ~ ")]
    end = r"\b" if len(phrase) <= 5 else ""
    return re.compile(rf"\b{gap.join(parts)}{end}", re.ASCII)


@lru_cache(maxsize=10_000)
def _prepare(phrase: str) -> tuple[list[str], re.Pattern[str] | None]:
    """Text that must be there, and for English a pattern to confirm it."""
    phrase = _normalise(phrase)
    if phrase.isascii():
        return phrase.split(" ~ "), _english(phrase)
    if "\u0b80" <= phrase[0] <= "\u0bff":
        # Tamil endings change the last vowel sign, so compare without it.
        phrase = phrase.rstrip(TAMIL_SIGNS)
    return [phrase], None


def _contains(text: str, phrase: str) -> bool:
    parts, pattern = _prepare(phrase)
    if not all(part in text for part in parts):
        return False
    if pattern is None:
        return True
    return any(
        not DENIED.search(text[max(0, m.start() - 60) : m.start()]) for m in pattern.finditer(text)
    )


@lru_cache(maxsize=10_000)
def _name(name: str) -> str:
    return _normalise(name)


def match_symptoms(text: str, knowledge: Knowledge, variant_id: str) -> list[str]:
    text = _normalise(text)
    return [
        s.id
        for s in knowledge.symptoms_for(variant_id)
        if any(_name(name) in text for name in s.name.values())
        or any(_contains(text, w) for words in s.words.values() for w in words)
    ]


def find_dtcs(text: str, knowledge: Knowledge) -> list[str]:
    found = dict.fromkeys(m.upper() for m in DTC_PATTERN.findall(text))
    return [code for code in found if code in knowledge.dtcs]


# --- providers ---------------------------------------------------------------


def _understand_prompt(knowledge: Knowledge, variant_id: str) -> str:
    listed = "\n".join(f"{s.id}: {s.name['en']}" for s in knowledge.symptoms_for(variant_id))
    return (
        "You read what a car mechanic or car owner in India says about a car problem. "
        "The text may be in any Indian language, mixed with English, or come from speech "
        "recognition with mistakes.\n"
        "Pick every symptom from the list that the speaker reports for this car. "
        "Do not pick a symptom that the speaker says is absent. Do not guess a cause. "
        "Return an empty list if nothing fits.\n\n"
        f"Symptoms:\n{listed}"
    )


def _translate_prompt(lang: str) -> str:
    return (
        f"Translate each text in the JSON list into {ENGLISH_NAMES[lang]} for a car mechanic in "
        "India. Use short, spoken sentences. Keep the common English words that mechanics say, "
        "written in the local script. Keep numbers, units and fault codes unchanged. Never drop a "
        "warning or a 'not'. Return one translation per text, in the same order."
    )


class ClaudeProvider:
    def __init__(self, api_key: str, model: str) -> None:
        self._client = anthropic.Anthropic(api_key=api_key, timeout=TIMEOUT, max_retries=1)
        self._model = model

    def ask[T: BaseModel](self, system: str, text: str, schema: type[T]) -> T:
        response = self._client.messages.parse(
            model=self._model,
            max_tokens=16_000,
            system=system,
            messages=[{"role": "user", "content": text}],
            output_config={"effort": "low"},
            output_format=schema,
        )
        if response.parsed_output is None:
            raise ValueError(f"no answer, stop reason {response.stop_reason}")
        return response.parsed_output


class MuseProvider:
    """Meta Model API, through its OpenAI-compatible chat completions endpoint."""

    def __init__(self, api_key: str, model: str, base_url: str) -> None:
        self._model = model
        self._client = httpx.Client(
            base_url=base_url, timeout=TIMEOUT, headers={"Authorization": f"Bearer {api_key}"}
        )

    def ask[T: BaseModel](self, system: str, text: str, schema: type[T]) -> T:
        shape = json.dumps(schema.model_json_schema())
        response = self._client.post(
            "/chat/completions",
            json={
                "model": self._model,
                "messages": [
                    {
                        "role": "developer",
                        "content": f"{system}\n\nReply with JSON only, matching: {shape}",
                    },
                    {"role": "user", "content": text},
                ],
            },
        )
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
        return schema.model_validate_json(content[content.index("{") : content.rindex("}") + 1])


class SarvamTranslator:
    def __init__(self, api_key: str) -> None:
        self._client = httpx.Client(
            base_url=SARVAM_URL, timeout=TIMEOUT, headers={"api-subscription-key": api_key}
        )

    def _one(self, text: str, lang: str) -> str:
        response = self._client.post(
            "/translate",
            json={
                "input": text,
                "source_language_code": "en-IN",
                "target_language_code": f"{lang}-IN",
                "model": "mayura:v1",
                "mode": "modern-colloquial",
            },
        )
        response.raise_for_status()
        return response.json()["translated_text"]

    def translate(self, texts: list[str], lang: str) -> list[str]:
        with ThreadPoolExecutor(max_workers=6) as pool:
            return list(pool.map(lambda t: self._one(t, lang), texts))


# --- facade ------------------------------------------------------------------


class Language:
    def __init__(self, settings: Settings) -> None:
        self.models: dict[str, ClaudeProvider | MuseProvider] = {}
        if settings.anthropic_api_key:
            self.models["claude"] = ClaudeProvider(
                settings.anthropic_api_key, settings.anthropic_model
            )
        if settings.muse_api_key:
            self.models["muse"] = MuseProvider(
                settings.muse_api_key, settings.muse_model, settings.muse_base_url
            )
        self._sarvam = (
            SarvamTranslator(settings.sarvam_api_key) if settings.sarvam_api_key else None
        )
        self._stored = {lang: load_translations(lang) for lang in LANGUAGES if lang != "en"}
        self._cache: dict[tuple[str, str], str] = {}
        self._rest_until: dict[str, float] = {}

    @property
    def can_translate(self) -> bool:
        return bool(self._sarvam or self.models)

    def understand(
        self, text: str, knowledge: Knowledge, variant_id: str, *, paid: bool = True
    ) -> Understanding:
        dtcs = find_dtcs(text, knowledge)
        allowed = {s.id for s in knowledge.symptoms_for(variant_id)}
        for name, model in self.models.items() if paid else ():
            try:
                pick = model.ask(_understand_prompt(knowledge, variant_id), text, SymptomPick)
            except PROVIDER_ERRORS as error:
                log.warning("%s could not read the text: %s", name, type(error).__name__)
                continue
            chosen = [s for s in dict.fromkeys(pick.symptom_ids) if s in allowed]
            return Understanding(symptoms=chosen, dtcs=dtcs, source=name)
        return Understanding(
            symptoms=match_symptoms(text, knowledge, variant_id), dtcs=dtcs, source="offline"
        )

    def localise(self, items: list[Text | str], lang: str) -> list[str]:
        """Text in `lang`: graph text, stored translation, live translation, then English."""
        english = [i if isinstance(i, str) else i["en"] for i in items]
        if lang == "en":
            return english
        stored = self._stored.get(lang, {})
        out = [
            (None if isinstance(i, str) else i.get(lang))
            or stored.get(e)
            or self._cache.get((lang, e))
            for i, e in zip(items, english, strict=True)
        ]
        missing = list(dict.fromkeys(e for o, e in zip(out, english, strict=True) if o is None))
        if not missing:
            return out
        resting = time.monotonic() < self._rest_until.get(lang, 0)
        found = {} if resting else self.translate(missing, lang)
        return [o or found.get(e, e) for o, e in zip(out, english, strict=True)]

    def translate(self, texts: list[str], lang: str) -> dict[str, str]:
        providers: list[tuple[str, Callable[[], list[str]]]] = []
        if self._sarvam:
            sarvam = self._sarvam
            providers.append(("sarvam", lambda: sarvam.translate(texts, lang)))
        for name, model in self.models.items():
            providers.append(
                (
                    name,
                    lambda m=model: (
                        m.ask(
                            _translate_prompt(lang),
                            json.dumps(texts, ensure_ascii=False),
                            Translations,
                        ).translations
                    ),
                )
            )
        for name, run in providers:
            try:
                result = run()
            except PROVIDER_ERRORS as error:
                log.warning("%s could not translate: %s", name, type(error).__name__)
                continue
            if len(result) != len(texts) or not all(r.strip() for r in result):
                log.warning("%s returned an incomplete translation", name)
                continue
            if len(self._cache) > CACHE_LIMIT:
                self._cache.clear()
            found = dict(zip(texts, result, strict=True))
            self._cache.update({(lang, source): target for source, target in found.items()})
            return found
        self._rest_until[lang] = time.monotonic() + REST_SECONDS
        return {}
