import re
from datetime import UTC, datetime

import pytest

from ustaad.demo_cases import CLUSTER, JOBS, generate
from ustaad.knowledge import load_seed, load_translations
from ustaad.translate_seed import collect

K = load_seed()


def test_core_languages_are_complete():
    for text in (
        [s.name for s in K.symptoms.values()]
        + [f.name for f in K.faults.values()]
        + [c.ask for c in K.checks.values()]
        + [s.text for s in K.safety.values()]
    ):
        assert {"en", "hi", "ta"} <= text.keys()


def test_every_fault_can_be_confirmed_and_repaired():
    for f in K.faults.values():
        assert max(f.checks.values()) >= 0.7, f.id
        assert len(f.repair.steps) >= 4, f.id


def test_every_symptom_and_check_is_used():
    assert {s for f in K.faults.values() for s in f.symptoms} == K.symptoms.keys()
    assert {c for f in K.faults.values() for c in f.checks} == K.checks.keys()


def test_high_voltage_faults_are_flagged():
    for f in K.faults.values():
        assert f.hv == (f.system == "High voltage"), f.id


def test_demo_cases_are_repeatable_and_labelled():
    now = datetime(2027, 1, 1, tzinfo=UTC)
    first = generate(K, now)
    assert first == generate(K, now)
    assert len(first) == JOBS + CLUSTER[3]
    assert {c.source for c in first} == {"demo"}


SCRIPT = {"hi": "\u0900-\u097f", "ta": "\u0b80-\u0bff"}
NOT = {
    "hi": ("मत", "नहीं", "न ", "बिना", "बंद"),
    "ta": ("ாதீர்கள்", "க்கூடாது", "ல்லை", "அல்ல", "ாமல்", "ாவிட்டால்", "ாது"),
}


@pytest.mark.parametrize("lang", ["hi", "ta"])
def test_stored_translations_are_complete_and_safe(lang):
    stored = load_translations(lang)
    assert stored.keys() == set(collect(K, lang)), "run translate_seed, or remove old lines"
    for english, text in stored.items():
        assert re.search(f"[{SCRIPT[lang]}]", text), english
        numbers = r"\b(?:P0\w{3}|\d+(?:\.\d+)?)\b"
        assert sorted(re.findall(numbers, english)) == sorted(re.findall(numbers, text)), english
        # A lost "not" turns a warning into an instruction.
        if re.search(r"\b(?:Do not|Never|must not)\b", english):
            assert any(word in text for word in NOT[lang]), english
