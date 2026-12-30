import json
from collections import Counter
from pathlib import Path

import pytest

from supply_adaptive import Plan
from supply_freeze_study import (
    ARMS,
    DAYS,
    HOURS,
    MODES,
    PRICES,
    REFERENCE,
    cost,
    latency,
    paired,
    run_day,
    score,
)
from supply_reliability_study import incident


def test_missing_and_outstanding_checks_are_billed_once():
    totals = Counter(
        total_minor=3100,
        post_minor=900,
        checks=5,
        post_checks=3,
        delivered=1,
        in_flight=1,
        omitted=3,
    )
    assert cost(totals, 5) == 5600
    assert cost(totals, 5, post=True) == 2400
    with pytest.raises(ValueError):
        cost(totals, -1)


def test_reconcile_wait_and_reject_incomplete_plans():
    world, _ = incident(888)
    with pytest.raises(ValueError):
        score(world, Plan({}, (), {}))
    row = score(world, Plan({s.shipment_id: "wait" for s in world.observed}, (), {}))
    assert row["wait_minor"] == row["total_minor"] and row["harmful"] == 0


def test_pairing_and_latency_sensitivity():
    group = [{"a": Counter(total_minor=3000), "b": Counter(total_minor=2000, checks=1)}]
    assert paired([group], "a", "b") == dict(mean_sim=5, interval=[5, 5], wins=1, losses=0)
    times = latency([(i * 1000000, i % 2) for i in range(1, 21)])
    assert times == dict(count=20, p50_ms=10, p95_ms=19, p95_plus_100ms_per_read=117)


def test_no_gap_equivalence_and_read_budget():
    times = {a: [] for a in ARMS}
    day = run_day(998, "continuous", times)
    assert day["accuracy"] == day["opening"]
    for a, samples in times.items():
        assert len(samples) == HOURS
        assert all(t >= 0 and 0 <= n <= 2 for t, n in samples)
        assert sum(n for _, n in samples) == day[a]["checks"]


def test_frozen_workload_is_fully_accounted():
    data = json.loads(Path("docs/data/supply-freeze-v1.json").read_bytes())
    groups = data["conditions"]
    assert set(groups) == set(MODES)
    for name, g in [*groups.items(), ("balanced", data["balanced"])]:
        n = DAYS * (len(MODES) if name == "balanced" else 1)
        for arm in ARMS:
            row = Counter(g[arm])
            assert row["decisions"] == n * HOURS
            assert row["shipments"] == 12 * n * HOURS
            assert row["unsafe"] == row["unresolved"] == 0
            assert row["harmful"] <= row["interventions"] <= row["shipments"]
            assert row["total_minor"] == row["delay_minor"] + row["intervention_minor"]
            assert row["checks"] == row["reads"] + row["probes"] <= 2 * row["decisions"]
            assert row["unchanged_reads"] <= row["reads"]
            assert row["checks"] == row["delivered"] + row["omitted"] + row["in_flight"]
            assert row["post_cost_sim"] == cost(row, REFERENCE, post=True) / 100
            assert row["cost_sim"] == {str(p): cost(row, p) / 100 for p in PRICES}
            if arm == "shipments":
                assert row["checks"] == 0
            else:
                margin = g["shipments"]["total_minor"] - row["total_minor"]
                assert row["break_even_sim"] == round(margin / (100 * row["checks"]), 3)
        for a, b in (("shipments", "accuracy"), ("shipments", "opening"), ("accuracy", "opening")):
            pair = g[b + "_vs_" + a]
            assert pair["wins"] + pair["losses"] <= n
            assert pair["mean_sim"] == round((g[a]["cost_sim"]["5"] - g[b]["cost_sim"]["5"]) / n, 2)
    for arm in ARMS:
        totals = data["balanced"][arm]
        for key in ("total_minor", "checks", "post_checks", "post_minor", "harm_minor"):
            assert totals.get(key, 0) == sum(g[arm].get(key, 0) for g in groups.values())
        times = data["local"]["latency"][arm]
        assert times["count"] == totals["decisions"]
        assert 0 <= times["p50_ms"] <= times["p95_ms"] <= times["p95_plus_100ms_per_read"]
    assert groups["continuous"]["accuracy"] == groups["continuous"]["opening"]
    missing = groups["blackout"]
    for arm in ARMS[1:]:
        assert missing[arm]["omitted"] == missing[arm]["post_checks"]
    # Only restart blocks a previously unqueried source until a new answer.
    assert missing["opening"]["post_minor"] == missing["shipments"]["post_minor"]


@pytest.mark.parametrize(("index", "delta"), [(209, 9500), (257, -12500)])
def test_unqueried_source_can_still_affect_accuracy_during_blackout(index, delta):
    day = run_day(index, "blackout", {a: [] for a in ARMS})
    assert day["accuracy"]["post_minor"] - day["shipments"]["post_minor"] == delta
    assert day["opening"]["post_minor"] == day["shipments"]["post_minor"]
