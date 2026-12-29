import json
from dataclasses import replace
from datetime import timedelta
from pathlib import Path

import pytest
from supply_chain.simulator import NOW

from supply_adaptive import Observation, plan
from supply_reliability_study import REGIONS, feed, incident
from supply_trust import HOUR, FeedbackPlanner, SourceTrust
from supply_trust_comparison import RESTART_DAYS, RESTART_MODES, restart_summary
from supply_trust_study import RESTART_PAIR, SHOCKS, simulate


def sources():
    audits, _ = feed(888, "stable", dict.fromkeys(REGIONS, True))
    return {
        k: SourceTrust(v, penalize_errors=True, cautious_restart=True) for k, v in audits.items()
    }


def begin(s, h):
    return s.begin_decision("simulated", s.audit.region, NOW + h * HOUR)


def observation(h, region="west"):
    now = NOW + h * HOUR
    return Observation(
        "simulated",
        region,
        now - timedelta(minutes=1),
        now + timedelta(minutes=8),
        "clear",
        "lane-" + region,
    )


def test_restart_requires_penalty_without_waiver():
    audit = sources()["west"].audit
    with pytest.raises(ValueError):
        SourceTrust(audit, cautious_restart=True)
    with pytest.raises(ValueError):
        SourceTrust(audit, penalize_errors=True, protect_quiet=True, cautious_restart=True)


def test_gap_clock_ignores_old_verification_and_health_queries():
    s = sources()["west"]
    assert begin(s, 0).weight == 1
    s.record(observation(0), NOW, probe=True)
    s.health("simulated", "west", NOW + 7 * HOUR)
    assert begin(s, 8).reason == "restarting"
    s.verify(observation(0), "clear", received=NOW + 8.5 * HOUR)
    assert begin(s, 9).evidence is None
    with pytest.raises(ValueError):
        s.record(observation(9), NOW + 9 * HOUR)
    with pytest.raises(ValueError):
        s.record(replace(observation(9), observed_at=NOW + 8 * HOUR), NOW + 9 * HOUR, probe=True)
    s.record(observation(9), NOW + 9 * HOUR, probe=True)
    s.verify(observation(9), "clear", received=NOW + 9.5 * HOUR)
    assert begin(s, 10).weight == 1
    assert begin(s, 17).reason != "restarting"
    assert begin(s, 25).reason == "restarting"
    assert not s.verify(observation(9), "clear", received=NOW + 26 * HOUR)
    assert begin(s, 27).reason == "restarting"
    assert begin(s, 145).reason == "unavailable"


def test_mistake_and_stale_success_do_not_reopen():
    s = sources()["west"]
    begin(s, 0)
    begin(s, 9)
    s.record(observation(9), NOW + 9 * HOUR, probe=True)
    s.verify(observation(9), "congested", received=NOW + 9.5 * HOUR)
    assert begin(s, 10).mistakes == 1
    s.record(observation(13), NOW + 13 * HOUR, probe=True)
    assert begin(s, 20).weight == 0
    s.verify(observation(13), "clear", received=NOW + 21 * HOUR)
    assert begin(s, 22).reason == "restarting"
    s.record(observation(22), NOW + 22 * HOUR, probe=True)
    s.verify(observation(22), "clear", received=NOW + 22.5 * HOUR)
    assert begin(s, 23).weight == 1


def portfolio(h):
    world, _ = incident(888)
    now = NOW + h * HOUR
    return tuple(
        s.model_copy(
            update=dict(
                observed_at=now,
                expires_at=now + HOUR,
                capacity=1,
                estimated_delay_hours={"east": 4, "north": 12, "west": 20}[s.region],
                delay_cost_minor_per_hour=2000,
            )
        )
        for s in world.agent_input()
    )


@pytest.mark.parametrize("success", [True, False])
def test_probe_priority_cooldown_and_no_influence_on_locked_plan(success):
    states = sources()
    for s in states.values():
        begin(s, 0)
    calls = []

    def read(tenant, region):
        calls.append(region)
        if not success:
            raise TimeoutError
        return observation(hour, region)

    agent = FeedbackPlanner(states, read)
    for hour, expected in [
        (9, ["west", "north"]),
        (10, ["east"]),
        (11, []),
        (13, ["west", "north"]),
    ]:
        calls.clear()
        now = NOW + hour * HOUR
        facts = portfolio(hour)
        assert agent.assess(facts, 50000, now=now) == plan(facts, 50000, now=now)
        assert calls == expected
        assert all(c.probe for c in agent.checks)
        assert len(agent.checks) == (len(expected) if success else 0)


def test_unaffected_lane_keeps_normal_reads_and_ineligible_lanes_are_skipped():
    states = sources()
    for s in states.values():
        begin(s, 0)
    begin(states["north"], 7)
    calls = []

    def read(tenant, region):
        calls.append(region)
        return observation(9, region)

    facts = tuple(
        s.model_copy(update={"facts_complete": False}) if s.region == "west" else s
        for s in portfolio(9)
    )
    agent = FeedbackPlanner(states, read)
    decision = agent.assess(facts, 50000, now=NOW + 9 * HOUR)
    assert agent.health["north"].weight == 1
    assert agent.health["east"].weight == 0
    assert "west" not in calls and "east" in calls and len(calls) <= 2
    assert all(step.region == "north" for step in decision.steps)
    assert len(decision.withheld) == 4


def test_control_invariance_and_cost_accounting():
    args = (888, "all_regions", 8, ("timely",), 150000, 160000)
    control = simulate(*args, policies=RESTART_PAIR)
    assert control["timely", "accuracy"] == control["timely", "restart"]
    paired = simulate(*args, policies=RESTART_PAIR, idle_hours=9)
    paired["timely", "restart"]["candidate_minor"] += 1
    with pytest.raises(ValueError, match="unaccounted"):
        restart_summary([paired], "timely")


def test_restart_evidence():
    report = json.loads(Path("docs/data/supply-restart-v1.json").read_text())
    assert set(report) == set(SHOCKS)
    for rows in report.values():
        assert set(rows) == {*RESTART_MODES, "continuous"}
        for mode, row in rows.items():
            base, candidate = (row["counts"][p] for p in RESTART_PAIR)
            delta = row["improvement"]
            for segment in ("first", "later"):
                assert (
                    delta[segment]["total_sim"]
                    == (base[segment + "_minor"] - candidate[segment + "_minor"]) / 100
                )
            assert (
                delta["total"]["total_sim"]
                == delta["first"]["total_sim"] + delta["later"]["total_sim"]
            )
            assert delta["total"]["days_better"] + delta["total"]["days_worse"] <= RESTART_DAYS
            assert (
                candidate["post_wins"] + candidate["post_losses"]
                <= candidate["post_changed"]
                <= 18 * RESTART_DAYS
            )
            assert candidate["reopened"] <= candidate["entered"] <= 3 * RESTART_DAYS
            for arm in (base, candidate):
                assert arm["first_probes"] <= 2 * RESTART_DAYS
                assert arm["post_reads"] + arm["post_probes"] <= 36 * RESTART_DAYS
            if mode == "continuous":
                assert base == candidate
            if mode in ("missing", "twelve_hours"):
                assert candidate["reopened"] == candidate["post_reads"] == 0
                assert delta["shipment_only"]["total_sim"] == 0
