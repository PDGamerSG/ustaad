import json

from ustaad import realworld
from ustaad.engine import Engine
from ustaad.knowledge import load_seed
from ustaad.models import Evidence
from ustaad.realworld import WordCounter, area_of, clean, load, rank_areas, score


def test_only_complaints_with_one_right_answer_are_used():
    assert area_of("SERVICE BRAKES, HYDRAULIC") == (True, "brakes")
    assert area_of("AIR BAGS,SEAT BELTS") == (True, None)
    assert area_of("ENGINE,POWER TRAIN") == (False, None)


def test_the_right_answer_is_not_in_the_text():
    text = clean("NHTSA Campaign Number: 21V461000 (Steering) however the FAILURE MILEAGE WAS 100")
    assert "Steering" not in text and "MILEAGE" not in text


def test_complaints_are_read_once(tmp_path, monkeypatch):
    monkeypatch.setattr(realworld, "YEARS", [2020, 2021])
    row = {"odiNumber": 1, "components": "STEERING", "summary": "Steering is heavy."}
    for year in realworld.YEARS:
        (tmp_path / f"a_b_{year}.json").write_text(json.dumps({"results": [row]}))
    [found] = load([("a", "b")], tmp_path)
    assert found.area == "steering"


def test_words_lead_to_the_right_system():
    engine = Engine(load_seed(), Evidence())

    def first(text: str) -> str | None:
        return next(iter(rank_areas(engine, "kiger-10t-cvt", text)), None)

    assert first("The power steering stopped working and it was hard to turn") == "steering"
    assert first("The CVT transmission shudders and slips when I accelerate") == "gearbox"
    assert first("The brakes would not stop the car, the brake pedal went to the floor") == "brakes"
    assert first("The instrument panel display goes blank") == "electrical"
    assert first("The airbag did not deploy in the crash") is None


def test_score_counts_what_it_says():
    s = score([("a", ["a"]), ("a", ["b", "a"]), ("b", ["b"]), ("a", []), (None, []), (None, ["a"])])
    assert (s.answered, s.first, s.top_two, s.quiet_outside) == (0.75, 2 / 3, 1, 0.5)
    assert s.average == 0.75


def test_the_classifier_to_compare_with_learns():
    rows = [("brake pedal soft", "brakes"), ("gear slips badly", "gearbox")] * 3
    train = [realworld.Complaint(id=i, model="x", text=t, area=a) for i, (t, a) in enumerate(rows)]
    assert WordCounter(train).rank("soft pedal")[0] == "brakes"
