from datetime import UTC, datetime, timedelta

import pytest

from ustaad.demo_cases import CLUSTER, generate
from ustaad.insights import WINDOW_DAYS, binomial_tail, build, find_clusters
from ustaad.knowledge import load_seed

K = load_seed()
NOW = datetime(2027, 1, 1, tzinfo=UTC)
CASES = [c for c in generate(K, NOW) if c.closed_at >= NOW - timedelta(days=WINDOW_DAYS)]


def test_binomial_tail():
    assert binomial_tail(0, 5, 0.3) == pytest.approx(1)
    assert binomial_tail(2, 2, 0.5) == pytest.approx(0.25)
    assert binomial_tail(1, 3, 0.5) == pytest.approx(0.875)


def test_radar_finds_the_planted_cluster_and_nothing_else():
    clusters = find_clusters(K, CASES, NOW)
    assert [(c.variant_id, c.fault_id) for c in clusters] == [CLUSTER[:2]]
    assert clusters[0].top_region == "rj"


def test_radar_rarely_raises_a_false_alarm():
    alarms = 0
    for seed in range(40):
        cases = [
            c
            for c in generate(K, NOW, seed)
            if c.closed_at >= NOW - timedelta(days=WINDOW_DAYS)
            and (c.variant_id, c.fault_id) != CLUSTER[:2]
        ]
        alarms += len(find_clusters(K, cases, NOW))
    assert alarms <= 2


def test_summary_numbers():
    result = build(K, CASES, NOW)
    assert result.jobs == len(CASES) == result.demo_jobs
    assert 0.7 < result.fixed_rate < 0.9
    assert sum(w.jobs for w in result.weeks) == result.jobs
    assert len(result.weeks) == 12


def test_no_cases():
    result = build(K, [], NOW)
    assert result.jobs == 0
    assert result.clusters == []
