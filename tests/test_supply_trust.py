import json
from dataclasses import replace
from datetime import timedelta
from fractions import Fraction
from pathlib import Path

import pytest
from supply_chain.simulator import NOW

from supply_adaptive import Observation, plan
from supply_reliability import Audit
from supply_reliability_study import REGIONS, feed, incident
from supply_trust import HOUR, Check, FeedbackPlanner, SourceTrust, discount
from supply_trust_comparison import AUDITS, DAYS, INCIDENTS, summarize
from supply_trust_comparison import MODES as COMPARISON_MODES
from supply_trust_study import HOURS, MODES, POLICIES, SHOCKS, STREAMS, simulate, stream


def source():
    return SourceTrust(Audit("simulated", "west", "lane-west", NOW - 24 * HOUR, 12, 11, 12, 1))


def report(n):
    at = NOW + n * HOUR
    return Observation("simulated", "west", at, at + timedelta(minutes=5), "clear", "lane-west")


def health(state, hour):
    return state.health("simulated", "west", NOW + hour * HOUR)


def test_discount_preserves_signal_odds_and_moves_both_posteriors_to_prior():
    base = health(source(), 0).evidence
    for w in (Fraction(0), Fraction(2, 5), Fraction(1)):
        adjusted = discount(base, w)
        assert sum(adjusted.clear) * sum(base.congested) == sum(adjusted.congested) * sum(
            base.clear
        )
        for signal in ("clear", "congested"):
            assert adjusted.posterior(signal) == w * base.posterior(signal) + (1 - w) / 3


def test_silence_gradually_removes_authority_without_inventing_misses():
    s = source()
    s.record(report(0), NOW)
    assert health(s, 0.5).weight == 1
    assert health(s, 1).weight == Fraction(2, 3)
    assert health(s, 5).weight == Fraction(1, 3)
    assert health(s, 8).reason == "stale"
    assert s.verify(report(0), "clear", received=NOW + 9 * HOUR)
    assert health(s, 10).checked == 1
    assert health(s, 10).evidence is None and not s.paused


def test_bounded_coverage_and_audit_expiry():
    s = source()
    for i in range(64):
        s.record(report(i), NOW + i * HOUR)
        if i == 10:
            assert health(s, i).due == 8
    assert health(s, 64).reason == "unavailable"
    with pytest.raises(ValueError):
        s.record(report(64), NOW + 64 * HOUR)
    assert health(source(), 145).evidence is None


def test_replay_ownership_and_clock():
    s = source()
    r = report(0)
    for bad in (
        replace(r, source="x"),
        replace(r, tenant="x"),
        replace(r, region="x"),
        replace(r, signal="unknown"),
        replace(r, expires_at=NOW),
        report(1),
    ):
        with pytest.raises(ValueError):
            s.record(bad, NOW)
    s.record(r, NOW)
    with pytest.raises(ValueError):
        s.record(r, NOW)
    for bad in (report(1), replace(r, tenant="x"), replace(r, signal="congested")):
        with pytest.raises(ValueError):
            s.verify(bad, "clear", received=NOW + HOUR)
    with pytest.raises(ValueError):
        s.verify(r, "clear", received=NOW)
    assert s.verify(r, "clear", received=NOW + HOUR)
    assert not s.verify(r, "clear", received=NOW + HOUR)
    with pytest.raises(ValueError, match="conflict"):
        s.verify(r, "congested", received=NOW + HOUR)
    for t in (0, 1):
        with pytest.raises(ValueError):
            health(s, t)
    assert health(s, 2).checked == 1


def test_late_answers_are_ordered_by_report_and_pause_is_latched():
    s = source()
    for i in range(7):
        s.record(report(i), NOW + i * HOUR)
    for i in (1, 2, 3, 4, 0):
        s.verify(report(i), "congested" if i <= 2 else "clear", received=NOW + 7 * HOUR)
    assert not s.paused and health(s, 8).checked == 5
    for i in (5, 6):
        s.verify(report(i), "congested", received=NOW + 9 * HOUR)
    assert not s.paused
    t = source()
    for i in range(6):
        t.record(report(i), NOW + i * HOUR)
    for i in (2, 0, 1, 3, 4, 5):
        t.verify(report(i), "congested" if i < 3 else "clear", received=NOW + 6 * HOUR)
    assert health(t, 7).reason == "paused"


def test_stale_probe_cannot_steer_current_actions_and_can_restore_weight():
    world, truth = incident(888)
    audits, reports = feed(888, "stable", truth)
    states = {r: SourceTrust(audits[r]) for r in REGIONS}
    for r, s in states.items():
        s.record(replace(reports[r], observed_at=NOW - 10 * HOUR), NOW - 10 * HOUR)
    agent = FeedbackPlanner(states, lambda tenant, region: reports[region])
    facts = world.agent_input()
    assert agent.assess(facts, 50000, now=NOW) == plan(facts, 50000, now=NOW)
    (probe,) = agent.checks
    assert probe.probe
    state = states[probe.report.region]
    state.verify(probe.report, probe.report.signal, received=NOW + HOUR / 2)
    assert state.health("simulated", probe.report.region, NOW + HOUR).weight == Fraction(3, 4)


def test_sample_selection_ignores_signal_and_verdict():
    for i in range(24):
        check = Check(report(i), NOW + i * HOUR, False)
        assert check.sample == replace(check, report=replace(report(i), signal="congested")).sample


def test_feedback_isolation_and_study_replay():
    modes = ("selective", "selective_sample", "missing", "timely")
    first = stream(888, "one_region", hours=1, modes=modes)
    assert len({r["candidate_minor"] for r in first.values()}) == 1
    assert all(r["changed_plans"] == 0 for r in first.values())
    assert stream(888, "one_region", hours=1, modes=tuple(reversed(modes))) == first


def test_frozen_evidence_accounting():
    results = json.loads(Path("docs/data/supply-trust-v1.json").read_text())
    assert set(results) == set(SHOCKS)
    for rows in results.values():
        assert set(rows) == set(MODES)
        assert (
            rows["selective"]["totals"]["previous_minor"]
            == rows["selective_sample"]["totals"]["previous_minor"]
        )
        for mode, row in rows.items():
            t = row["totals"]
            assert t["wins"] + t["losses"] <= t["changed_plans"] <= len(STREAMS) * HOURS
            assert t["reads"] + t["probes"] <= 2 * len(STREAMS) * HOURS
            assert (
                t["reads"] + t["probes"]
                == t.get("omitted", 0) + t.get("delivered", 0) + t["in_flight"]
            )
            assert t["gain_minor"] - t["loss_minor"] == t["previous_minor"] - t["candidate_minor"]
            assert (
                row["improvement"]["previous"]["net_sim"]
                == (t["previous_minor"] - t["candidate_minor"]) / 100
            )
            if mode == "missing":
                assert (
                    t.get("healthy_pauses", 0) == t.get("changed_pauses", 0) == t["recovered"] == 0
                )


@pytest.mark.parametrize("quiet", [False, True])
@pytest.mark.parametrize("age", [0.75, 1, 4, 10])
def test_mistake_penalizes_even_if_it_would_clear_the_queue(quiet, age):
    missing, wrong = (
        SourceTrust(source().audit, penalize_errors=True, protect_quiet=quiet) for _ in range(2)
    )
    for s in (missing, wrong):
        s.record(report(0), NOW)
        s.verify(report(0), "clear", received=NOW + HOUR / 2)
        s.record(report(1), NOW + HOUR)
    at = NOW + (1 + age - 0.1) * HOUR
    assert wrong.verify(report(1), "congested", received=at)
    assert not wrong.verify(report(1), "congested", received=at)
    expected = health(missing, 1 + age)
    actual = health(wrong, 1 + age)
    assert actual.mistakes == 1 and actual.weight == expected.weight / 2
    assert actual.checked == expected.checked + int(age >= 1)
    if age >= 1:
        assert not actual.idle_decay_waived


def test_recovery_requires_newer_success_and_respects_pause():
    s = SourceTrust(source().audit, penalize_errors=True, protect_quiet=True)
    for i in range(4):
        s.record(report(i), NOW + i * HOUR)
    for i in (2, 1, 0):
        s.verify(report(i), "clear" if i == 0 else "congested", received=NOW + 4 * HOUR)
    assert health(s, 5).mistakes == 2
    s.verify(report(3), "clear", received=NOW + 6 * HOUR)
    assert health(s, 7).mistakes == 0 and health(s, 7).weight == 1
    # Clearing the penalty does not erase the two errors from the last four.
    s.record(report(8), NOW + 8 * HOUR)
    s.verify(report(8), "congested", received=NOW + 8.5 * HOUR)
    assert s.paused
    with pytest.raises(ValueError):
        s.record(report(9), NOW + 9 * HOUR)
    assert health(s, 22).reason == "paused"


def test_quiet_waiver_requires_no_overdue_checks_in_entire_history():
    for missing in (True, False):
        s = SourceTrust(source().audit, protect_quiet=True)
        for i in range(9):
            s.record(report(i), NOW + i * HOUR)
            if i or not missing:
                s.verify(report(i), "clear", received=NOW + (i + 0.5) * HOUR)
        result = health(s, 18)
        assert result.due == result.checked == 8
        assert result.idle_decay_waived == (not missing)
        assert result.weight == int(not missing)
        assert health(s, 145).evidence is None


def test_offline_arms_are_paired_isolated_and_independent_of_iteration_order():
    args = (888, "one_region", 7, ("timely",), AUDITS, INCIDENTS)
    rows = simulate(*args, idle_hours=9)
    assert simulate(*args, idle_hours=9, policies=("v1", "both", "quiet", "accuracy")) == rows
    assert rows["timely", "quiet"]["waived"] > 0
    assert rows["timely", "v1"]["waived"] == 0
    assert rows["timely", "v1"]["penalized"] == 0
    rows["timely", "both"]["wait_minor"] += 1
    with pytest.raises(ValueError, match="unpaired control"):
        summarize([rows], "timely")


def test_factorial_evidence_accounts_for_every_read_and_paired_cost():
    evidence = json.loads(Path("docs/data/supply-trust-factorial-v2.json").read_text())
    assert set(evidence) == set(SHOCKS)
    for cells in evidence.values():
        assert set(cells) == {*COMPARISON_MODES, "gap"}
        for mode, cell in cells.items():
            costs = {p: cell[p]["counts"]["candidate_minor"] for p in POLICIES}
            for p in POLICIES:
                c = cell[p]["counts"]
                assert c["v1_wins"] + c["v1_losses"] <= c["v1_changed"] <= DAYS * HOURS
                assert c["reads"] + c["probes"] <= 2 * DAYS * HOURS
                assert c["reads"] + c["probes"] == c["omitted"] + c["in_flight"] + c["delivered"]
                if p in ("v1", "quiet"):
                    assert c["penalized"] == 0
                if p in ("v1", "accuracy"):
                    assert c["waived"] == 0
                for baseline, delta in cell[p]["versus"].items():
                    assert delta["total_sim"] == (costs[baseline] - costs[p]) / 100
                    assert delta["days_better"] + delta["days_worse"] <= DAYS
            assert (
                cell["interaction"]["total_sim"]
                == (costs["accuracy"] + costs["quiet"] - costs["v1"] - costs["both"]) / 100
            )
            if mode == "missing":
                assert len(set(costs.values())) == 1
