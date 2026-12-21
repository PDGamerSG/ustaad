import json

import httpx
import pytest

from ustaad.config import Settings
from ustaad.knowledge import load_seed
from ustaad.language import (
    Language,
    SarvamTranslator,
    SymptomPick,
    Translations,
    find_dtcs,
    match_symptoms,
)
from ustaad.voice import Voice, VoiceError

K = load_seed()


def offline(**keys) -> Language:
    return Language(Settings(_env_file=None, **keys))


class FakeModel:
    def __init__(self, answer=None, error=None):
        self.answer, self.error, self.calls = answer, error, 0

    def ask(self, system, text, schema):
        self.calls += 1
        if self.error:
            raise self.error
        return self.answer


@pytest.mark.parametrize(
    ("variant", "text", "expected"),
    [
        ("kiger-10t", "Car has no power and there is a whistling sound", {"low_power", "whistle"}),
        ("kwid-10", "gaadi jhatka maarti, mileage kam", {"jerk_acceleration", "poor_mileage"}),
        ("kwid-10", "गाड़ी झटके मार रही है और माइलेज कम है", {"jerk_acceleration", "poor_mileage"}),
        ("triber-10", "खड़ी गाड़ी में इंजन काँप रहा है", {"rough_idle"}),
        ("triber-10", "खड़ी गाड़ी में इंजन कांप रहा है", {"rough_idle"}),
        ("kiger-10t", "வண்டியில் பிக்கப் இல்லை, விசில் சத்தம் வருது", {"low_power", "whistle"}),
        ("kwid-10", "டிராஃபிக்ல வண்டி சூடாகிறது", {"overheating"}),
        ("kiger-ev", "car is not charging and range is low", {"ev_no_charge", "ev_range_drop"}),
        ("kwid-10", "I want to go back to Chennai", set()),
        ("kwid-10", "brakes are not working", {"soft_brake_pedal"}),
        ("kwid-10", "the brakes failed", {"soft_brake_pedal"}),
        ("kwid-10", "brake pedal goes to the floor", {"soft_brake_pedal"}),
        ("kwid-10", "engine is on fire", {"burning_smell"}),
        ("kiger-ev", "there is a burning smell", {"burning_smell"}),
        ("kwid-10", "बोनट से धुआँ निकल रहा है", {"burning_smell"}),
        ("kwid-10", "வண்டியில் எரியும் வாசனை வருது", {"burning_smell"}),
        ("kwid-10", "strong smell of petrol inside the car", {"fuel_smell"}),
        ("kiger-ev", "I got an electric shock from the door", {"ev_shock"}),
    ],
)  # fmt: skip
def test_offline_matcher(variant, text, expected):
    assert set(match_symptoms(text, K, variant)) == expected


def test_each_symptom_name_is_understood_offline():
    """What the screen shows must also work when a person says it."""
    missed = [
        (s.id, lang)
        for s in K.symptoms.values()
        for lang in ("en", "hi", "ta")
        for v in K.variants
        if s in K.symptoms_for(v) and s.id not in match_symptoms(s.name[lang], K, v)
    ]
    assert missed == []


def test_fault_codes_are_read_from_text():
    heard = offline().understand("scanner shows p0299 and P9999", K, "kiger-10t")
    assert heard.dtcs == ["P0299"]
    assert heard.source == "offline"


def test_model_cannot_invent_symptoms():
    language = offline()
    language.models = {
        "claude": FakeModel(SymptomPick(symptom_ids=["low_power", "made_up", "ev_no_charge"]))
    }
    heard = language.understand("weak", K, "kwid-10")
    assert heard.symptoms == ["low_power"]
    assert heard.source == "claude"


def test_understanding_falls_back_in_order():
    language = offline()
    broken = FakeModel(error=httpx.ConnectError("down"))
    language.models = {"claude": broken, "muse": FakeModel(SymptomPick(symptom_ids=["whistle"]))}
    assert language.understand("seeti", K, "kiger-10t").source == "muse"
    language.models = {"claude": broken}
    heard = language.understand("whistling", K, "kiger-10t")
    assert (heard.source, heard.symptoms) == ("offline", ["whistle"])


def test_localise_prefers_graph_text_then_translates_once():
    language = offline()
    model = FakeModel(Translations(translations=["T1"]))
    language.models = {"claude": model}
    items = [{"en": "Hello", "hi": "नमस्ते"}, "Open the cap"]
    assert language.localise(items, "hi") == ["नमस्ते", "T1"]
    assert language.localise(items, "hi") == ["नमस्ते", "T1"]
    assert model.calls == 1


def test_localise_rejects_a_short_translation_and_keeps_english():
    language = offline()
    language.models = {"claude": FakeModel(Translations(translations=["only one"]))}
    assert language.localise(["Step one", "Step two"], "te") == ["Step one", "Step two"]


def _transport(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_sarvam_translate_request():
    def handler(request):
        body = json.loads(request.content)
        assert request.headers["api-subscription-key"] == "k"
        assert (body["source_language_code"], body["target_language_code"]) == ("en-IN", "te-IN")
        return httpx.Response(200, json={"translated_text": f"te:{body['input']}"})

    sarvam = SarvamTranslator("k")
    sarvam._client = httpx.Client(
        base_url="https://api.sarvam.ai",
        headers={"api-subscription-key": "k"},
        transport=httpx.MockTransport(handler),
    )
    assert sarvam.translate(["a", "b"], "te") == ["te:a", "te:b"]


def test_speech_moves_to_gnani_when_sarvam_fails():
    def handler(request):
        if "sarvam" in request.url.host:
            return httpx.Response(500)
        assert request.headers["X-API-Key-ID"] == "g"
        assert b'name="audio_file"' in request.content
        return httpx.Response(200, json={"success": True, "transcript": "गाड़ी"})

    settings = Settings(_env_file=None, sarvam_api_key="s", gnani_api_key="g")
    voice = Voice(settings, _transport(handler))
    assert voice.transcribe(b"x", "a.webm", "audio/webm", "hi") == ("गाड़ी", "gnani")


def test_speech_error_when_all_providers_fail():
    settings = Settings(_env_file=None, sarvam_api_key="s")
    voice = Voice(settings, _transport(lambda r: httpx.Response(429)))
    with pytest.raises(VoiceError):
        voice.transcribe(b"x", "a.webm", "audio/webm", "hi")
    with pytest.raises(VoiceError):
        voice.speak("hello", "en")


def test_stored_translations_are_used_without_a_provider(monkeypatch):
    monkeypatch.setattr(
        "ustaad.language.load_translations", lambda lang: {"Open the cap": f"{lang}:cap"}
    )
    assert offline().localise(["Open the cap", "New text"], "te") == ["te:cap", "New text"]


def test_translate_seed_keeps_corrections(monkeypatch, tmp_path):
    from ustaad import translate_seed

    class FakeLanguage:
        can_translate = True

        def __init__(self, settings):
            pass

        def translate(self, texts, lang):
            return {t: f"{lang}:{t}" for t in texts}

    step = K.faults["boost_hose_leak"].repair.steps[0]
    path = tmp_path / "translations" / "hi.json"
    monkeypatch.setattr(translate_seed, "Language", FakeLanguage)
    monkeypatch.setattr(translate_seed, "translations_path", lambda lang: path)
    monkeypatch.setattr(translate_seed, "load_translations", lambda lang: {step: "corrected"})
    translate_seed.main(["hi"])
    stored = json.loads(path.read_text(encoding="utf-8"))
    assert stored[step] == "corrected"
    assert stored.keys() >= set(translate_seed.collect(K, "hi"))


def test_a_code_next_to_hindi_or_tamil_letters_is_found():
    assert find_dtcs("P0299नहीं", K) == ["P0299"]
    assert find_dtcs("குறியீடுP0299", K) == ["P0299"]
    assert find_dtcs("XP0299", K) == []


def test_a_broken_translator_is_not_asked_again_at_once():
    language = Language(Settings(_env_file=None))

    class Broken:
        calls = 0

        def ask(self, *_):
            Broken.calls += 1
            raise ValueError

    language.models = {"claude": Broken()}
    assert language.localise(["Wait"], "te") == ["Wait"]
    assert language.localise(["Wait"], "te") == ["Wait"]
    assert Broken.calls == 1
