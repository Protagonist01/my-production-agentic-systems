import json
from dataclasses import replace
from datetime import timedelta
from pathlib import Path

import pytest
from supply_chain.simulator import NOW

from supply_adaptive import Observation
from supply_feedback_delivery import (
    HOURS,
    MODES,
    STREAMS,
    Monitor,
    Verdict,
    delay,
    stream,
)
from supply_reliability import Audit


def monitor():
    return Monitor(
        {"west": Audit("simulated", "west", "feed", NOW - timedelta(days=1), 12, 11, 12, 1)}
    )


def bulletin(n):
    now = NOW + timedelta(hours=n)
    return Observation(
        "simulated", "west", now - timedelta(minutes=1), now + timedelta(minutes=8), "clear", "feed"
    )


def test_delayed_verdict_is_never_used_at_or_before_arrival():
    arm = monitor()
    arm.schedule("six_hours", 1, NOW, bulletin(0), "congested")
    arm.deliver(NOW + timedelta(hours=5, minutes=30), 5)
    assert not arm.history["west"].recent
    assert arm.finish()["in_flight"] == 1
    arm.deliver(NOW + timedelta(hours=6), 6)
    assert arm.history["west"].recent == (False,)
    assert arm.finish()["accepted_wrong"] == 1


def test_missing_is_not_an_error_or_a_success():
    arm = monitor()
    for n in range(6):
        arm.schedule("missing", n, NOW + timedelta(hours=n), bulletin(n), "congested")
    arm.deliver(NOW + timedelta(hours=20), 20)
    assert not arm.history["west"].recent
    assert arm.finish() == {"omitted": 6, "wrong": 6, "in_flight": 0}
    assert not arm.history["west"].usable("simulated", "west", NOW + timedelta(days=7))


def test_out_of_order_and_simultaneous_checks_have_separate_accounting():
    arm = monitor()
    arm.pending = [
        Verdict(NOW + timedelta(hours=4), bulletin(0), "congested"),
        Verdict(NOW + timedelta(hours=3), bulletin(1), "clear"),
        Verdict(NOW + timedelta(hours=3), bulletin(2), "congested"),
    ]
    arm.counts.update(correct=1, wrong=2)
    arm.deliver(NOW + timedelta(hours=5), 5)
    assert arm.history["west"].recent == (True,)
    assert arm.finish()["out_of_order"] == 2
    arm.pending = [Verdict(NOW + timedelta(hours=6), replace(bulletin(0), source="other"), "clear")]
    with pytest.raises(ValueError):
        arm.deliver(NOW + timedelta(hours=7), 7)


def test_pause_only_follows_received_misses_and_later_checks_do_not_reopen():
    arm = monitor()
    for n in range(4):
        arm.schedule("six_hours", n, NOW + timedelta(hours=n), bulletin(n), "congested")
    arm.deliver(NOW + timedelta(hours=7), 7)
    assert arm.pauses == {}
    arm.deliver(NOW + timedelta(hours=8), 8)
    assert arm.pauses == {"west": 8}
    arm.deliver(NOW + timedelta(hours=9), 9)
    assert arm.finish()["after_pause"] == 1
    assert arm.history["west"].paused


def test_partial_arms_match_masks_without_outcome_peeking():
    for n in range(50):
        a = delay("half", n, "west", True)
        b = delay("half_six_hours", n, "west", False)
        assert (a is None) == (b is None)
        assert a == delay("half", n, "west", False)
    with pytest.raises(ValueError):
        delay("unexpected", 0, "west", True)


def test_scoped_plan_reuse_matches_full_independent_planning(monkeypatch):
    monkeypatch.setattr("supply_feedback_delivery.HOURS", 12)
    assert stream(0, True) == stream(0, True, reuse=False)


def test_published_arm_denominators():
    path = Path(__file__).resolve().parents[1] / "docs/data/supply-delivery-v1.json"
    data = json.loads(path.read_bytes())
    assert data["streams"] == len(STREAMS) and data["hours"] == HOURS
    assert not data["release_allowed"]
    for scenario in ("stable", "reversal"):
        arms = data[scenario]
        assert set(arms) == set(MODES)
        timely = arms["timely"]["totals"]
        for name, arm in arms.items():
            totals = arm["totals"]
            assert totals["wait_minor"] == timely["wait_minor"]
            assert totals["no_reads_minor"] == timely["no_reads_minor"]
            assert totals["total_minor"] - timely["total_minor"] == (
                arm["post_extra_minor"] + arm["pre_extra_minor"]
            )
            reads = totals["correct"] + totals["wrong"]
            assert reads <= len(STREAMS) * HOURS * 2
            assert reads == sum(
                totals.get(k, 0)
                for k in (
                    "accepted_correct",
                    "accepted_wrong",
                    "after_pause",
                    "omitted",
                    "out_of_order",
                    "in_flight",
                )
            )
            if name == "missing":
                assert reads == totals["omitted"]
                assert not arm["false_pauses"] and not arm["detected"]


def test_outcome_blind_control_and_selective_replay():
    folder = Path(__file__).resolve().parents[1] / "docs/data"
    matched = json.loads((folder / "supply-delivery-selection-v1.json").read_bytes())
    baseline = json.loads((folder / "supply-delivery-v1.json").read_bytes())
    assert matched["exploratory"] and not matched["release_allowed"]
    selective = matched["totals"]["selective"]
    for k, v in baseline["reversal"]["selective"]["totals"].items():
        assert selective[k] == v
    for seed in range(80):
        for control in ("random_82", "random_18"):
            assert delay(control, seed, "north", True) == delay(control, seed, "north", False)
    assert matched["totals"]["coverage_control"]["detected"] == 37
    assert matched["post_extra_minor"] == 509500
