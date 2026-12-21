from datetime import datetime, timedelta

from ustaad.backtest import Event, found_early, replay

START = datetime(2020, 1, 6)
QUIET, LOUD = ("a", "engine"), ("b", "brakes")


def test_a_sudden_rise_is_found_and_only_in_its_group():
    events = [Event(START + timedelta(days=d), QUIET) for d in range(300)]
    events += [Event(START + timedelta(days=200 + d // 2), LOUD) for d in range(30)]
    alarms = replay(sorted(events), START)
    assert list(alarms) == [LOUD] and len(alarms[LOUD]) == 1

    [week] = alarms[LOUD]
    assert START + timedelta(days=200) < week < START + timedelta(days=230)
    assert found_early(alarms, Event(week + timedelta(days=60), LOUD))
    assert not found_early(alarms, Event(week, LOUD))
    assert not found_early(alarms, Event(week + timedelta(days=400), LOUD))
    assert not found_early(alarms, Event(week + timedelta(days=60), QUIET))
