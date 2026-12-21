"""Turns live car signals into evidence for the diagnosis engine.

Stateless: the car sends the samples of the last minute or two, and gets an
answer. No vehicle id, owner or position is needed or stored.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal, Self

import yaml
from pydantic import BaseModel, Field, model_validator

from ustaad.engine import Answer
from ustaad.models import Knowledge, Text

Value = bool | float | str

# A longer gap means the link to the car was lost, so older samples do not count.
MAX_GAP_SECONDS = 5.0


class Sample(BaseModel):
    t: float
    """Seconds on any steady clock."""
    values: dict[str, Value] = Field(max_length=60)
    """Values by Vehicle Signal Specification path."""


class Condition(BaseModel):
    signal: str
    above: float | None = None
    below: float | None = None
    swing_above: float | None = None
    one_of: list[Value] | None = Field(default=None, alias="is")

    @model_validator(mode="after")
    def one_test(self) -> Self:
        tests = (self.above, self.below, self.swing_above, self.one_of)
        if sum(t is not None for t in tests) != 1:
            raise ValueError(f"condition on {self.signal} needs exactly one test")
        return self

    def holds(self, value: Value) -> bool:
        if self.one_of is not None:
            return value in self.one_of
        if isinstance(value, str):
            return False
        return value > self.above if self.above is not None else value < self.below


class Rule(BaseModel):
    id: str
    applies: str
    text: Text
    when: list[Condition]
    seconds: float = 0
    once: bool = False
    symptom: str | None = None
    check: str | None = None
    answer: Literal["yes", "no"] | None = None
    action: Text | None = None

    @model_validator(mode="after")
    def one_result(self) -> Self:
        if (self.symptom is None) == (self.check is None) or (self.check is None) != (
            self.answer is None
        ):
            raise ValueError(f"rule {self.id} must give a symptom, or a check with its answer")
        return self

    @property
    def is_problem(self) -> bool:
        return self.symptom is not None or self.answer == "yes"


class SignalBook(BaseModel):
    signals: dict[str, list[str]]
    rules: list[Rule]
    actions: dict[str, Text]
    code_stored: Text


@lru_cache
def load_book() -> SignalBook:
    path = Path(__file__).parent / "knowledge" / "signals.yaml"
    return SignalBook.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))


def validate_book(book: SignalBook, k: Knowledge) -> None:
    """Fail at start-up if a rule points to something that does not exist."""
    tags = {t for v in k.variants.values() for t in v.tags}
    names = book.signals.keys() | {"cell_spread"}
    for r in book.rules:
        wrong = {c.signal for c in r.when} - names
        wrong |= {r.applies} - tags
        wrong |= {r.symptom} - k.symptoms.keys() - {None}
        wrong |= {r.check} - k.checks.keys() - {None}
        if wrong:
            raise ValueError(f"signal rule {r.id} refers to unknown names: {sorted(wrong)}")


def read(sample: Sample, book: SignalBook) -> dict[str, Value]:
    """Short names instead of paths. The worst wheel stands for all wheels."""
    out: dict[str, Value] = {}
    for name, paths in book.signals.items():
        found = [sample.values[p] for p in paths if p in sample.values]
        # One wheel may send text and another one a number. Those cannot be compared.
        found = [v for v in found if not isinstance(v, str)] or found
        if found:
            out[name] = found[0] if len(found) == 1 else max(found)
    low, high = out.get("cell_low"), out.get("cell_high")
    if isinstance(low, float) and isinstance(high, float):
        out["cell_spread"] = high - low
    return out


def _recent(samples: list[Sample], seconds: float) -> list[Sample] | None:
    """The samples that cover the last `seconds` without a gap, or None."""
    window = [samples[-1]]
    for s in reversed(samples[:-1]):
        if window[-1].t - window[0].t >= seconds:
            break
        if window[0].t - s.t > MAX_GAP_SECONDS:
            break
        window.insert(0, s)
    return window if window[-1].t - window[0].t >= seconds else None


def _matches(rule: Rule, samples: list[Sample], rows: dict[float, dict[str, Value]]) -> bool:
    def passes(row: dict[str, Value]) -> bool:
        return all(
            c.signal in row and (c.swing_above is not None or c.holds(row[c.signal]))
            for c in rule.when
        )

    if rule.once:
        return any(passes(rows[s.t]) for s in samples)
    window = _recent(samples, rule.seconds)
    if window is None or not all(passes(rows[s.t]) for s in window):
        return False
    for c in rule.when:
        if c.swing_above is not None:
            values = [float(rows[s.t][c.signal]) for s in window]
            if max(values) - min(values) <= c.swing_above:
                return False
    return True


def _moving(rows: list[dict[str, Value]]) -> bool:
    """An adapter can miss a value, so the last known speed counts. A car that sends data
    but no speed counts as moving, because then the driver sees no details."""
    known = [r["speed"] for r in rows if isinstance(r.get("speed"), int | float)]
    return known[-1] > 0.5 if known else bool(rows)


class CarEvidence(BaseModel):
    moving: bool
    matched: list[str]
    problems: list[Rule]
    symptoms: list[str]
    answers: list[Answer]


def evaluate(
    book: SignalBook,
    k: Knowledge,
    variant_id: str,
    samples: list[Sample],
    earlier: list[str] | None = None,
) -> CarEvidence:
    """`earlier` names rules that already matched in this trip."""
    samples = sorted(samples, key=lambda s: s.t)
    rows = {s.t: read(s, book) for s in samples}
    tags = k.variants[variant_id].tags
    rules = [r for r in book.rules if r.applies in tags]
    hits = [r for r in rules if r.id in (earlier or ()) or (samples and _matches(r, samples, rows))]

    answers: dict[str, Answer] = {}
    for r in sorted(hits, key=lambda r: r.answer == "yes"):  # a problem wins over "normal"
        if r.check:
            answers[r.check] = Answer(check_id=r.check, result=r.answer, by_car=True)
    return CarEvidence(
        moving=_moving([rows[s.t] for s in samples]),
        matched=[r.id for r in hits],
        problems=[r for r in hits if r.is_problem],
        symptoms=list(dict.fromkeys(r.symptom for r in hits if r.symptom)),
        answers=list(answers.values()),
    )
