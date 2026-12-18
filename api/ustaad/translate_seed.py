"""Translate all graph text once and store it: python -m ustaad.translate_seed hi ta te

Needs a Sarvam, Claude or Muse key. Stored text makes the app faster, works
offline and lets a native speaker correct the wording in a plain JSON file.
Run it again after the seed changes: only new text is translated, and existing
lines, including corrections, stay as they are.
"""

import json
import sys

from ustaad.config import get_settings
from ustaad.knowledge import load_seed, load_translations, translations_path
from ustaad.language import LANGUAGES, Language
from ustaad.models import Knowledge
from ustaad.signals import load_book

BATCH = 20


def collect(k: Knowledge, lang: str) -> list[str]:
    """English texts that have no `lang` version in the graph."""
    by_language = (
        [s.name for s in k.symptoms.values()]
        + [c.ask for c in k.checks.values()]
        + [s.text for s in k.safety.values()]
        + [f.name for f in k.faults.values()]
        + [t for r in load_book().rules for t in (r.text, r.action) if t]
        + [*load_book().actions.values(), load_book().code_stored]
    )
    texts = [t["en"] for t in by_language if lang not in t]
    texts += [c.how for c in k.checks.values()]
    texts += [f.owner for f in k.faults.values()]
    texts += [step for f in k.faults.values() for step in f.repair.steps]
    texts += [f"{d.code} {d.name}" for d in k.dtcs.values()]
    return list(dict.fromkeys(texts))


def main(langs: list[str]) -> None:
    unknown = set(langs) - (LANGUAGES.keys() - {"en"})
    if not langs or unknown:
        raise SystemExit(f"Name one or more of: {', '.join(x for x in LANGUAGES if x != 'en')}")
    language = Language(get_settings())
    if not language.can_translate:
        raise SystemExit("Set SARVAM_API_KEY, ANTHROPIC_API_KEY or MUSE_API_KEY first.")

    knowledge = load_seed()
    for lang in langs:
        stored = load_translations(lang)
        todo = [t for t in collect(knowledge, lang) if t not in stored]
        path = translations_path(lang)
        path.parent.mkdir(exist_ok=True)
        for start in range(0, len(todo), BATCH):
            stored |= language.translate(todo[start : start + BATCH], lang)
            path.write_text(
                json.dumps(stored, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                encoding="utf-8",
            )
        missing = sum(t not in stored for t in todo)
        print(f"{lang}: {len(todo) - missing} translated, {missing} failed, {len(stored)} stored")


if __name__ == "__main__":
    main(sys.argv[1:])
