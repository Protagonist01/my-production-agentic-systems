import json
from dataclasses import replace
from datetime import timedelta
from fractions import Fraction
from pathlib import Path

import pytest
from supply_chain.action_contracts import POLICY, Shipment
from supply_chain.simulator import NOW

from supply_adaptive import Observation
from supply_feedback_study import stream
from supply_loss_review import review
from supply_reliability import HOURS, Audit, ReliablePlanner
from supply_reliability_study import MODES, SEEDS, compare, feed, incident
from supply_reports import Bulletin, report_reader

AUDIT = Audit("simulated", "north", "verified", NOW - timedelta(hours=3), 12, 11, 12, 1)
FACT = Shipment(
    tenant_id="simulated",
    region="north",
    shipment_id="freight",
    observed_at=NOW,
    expires_at=NOW + timedelta(minutes=10),
    estimated_delay_hours=10,
    delay_cost_minor_per_hour=1500,
)
REPORT = Observation("simulated", "north", NOW, NOW + timedelta(minutes=3), "clear", "verified")
FILES = Path(__file__).resolve().parents[1] / "docs/data"


def test_loss_audit_reconciles_every_parcel_and_fitted_aggregates():
    data = review()
    assert data == json.loads((FILES / "supply-loss-review-v2.json").read_bytes())
    assert data["training_hours"] == json.loads(json.dumps(HOURS))
    rows = data["losses"]
    assert len(rows) == 10 and sum(r["final_excess"] for r in rows) == 1310
    assert sum(r["report_change"] for r in rows) == 100
    assert [r["seed"] for r in rows if r["prior_excess"] < 0] == [41007, 41018]
    for r in rows:
        assert sum(p["change"] for p in r["parcels"]) == r["report_change"]
        assert sum(p["excess"] for p in r["parcels"]) == r["final_excess"]
        assert r["prior_excess"] + r["report_change"] == r["final_excess"]


def test_bayes_weights_distinguish_false_clear_and_false_congestion():
    evidence = AUDIT.usable("simulated", "north", NOW)
    assert evidence.posterior("clear") == Fraction(3, 4)
    assert evidence.posterior("congested") == Fraction(1, 13)
    assert evidence.posterior("unknown") == Fraction(1, 3)


@pytest.mark.parametrize(
    "change",
    [
        {"source": ""},
        {"tenant": "foreign"},
        {"region": "elsewhere"},
        {"actual_clear": 5},
        {"actual_congested": -1},
        {"through": NOW},
        {"through": NOW + timedelta(days=1)},
        {"through": NOW - timedelta(days=8)},
        {"reported_clear_when_clear": 13},
        {"reported_clear_when_clear": True},
        {"reported_clear_when_congested": 12},
        {"reported_clear_when_clear": 6, "reported_clear_when_congested": 6},
        {"reported_clear_when_clear": 1, "reported_clear_when_congested": 11},
    ],
)
def test_unusable_audits_never_trigger_a_read(change):
    def fail(*args):
        pytest.fail("untrusted query")

    planner = ReliablePlanner({"north": replace(AUDIT, **change)}, fail)
    assert not planner.assess((FACT,), 50000, now=NOW).steps
    assert planner((FACT,), 50000, now=NOW) == ReliablePlanner({}, None)((FACT,), 50000, now=NOW)


def test_audit_cannot_be_borrowed_by_another_source_or_overrule_missing_facts():
    p = ReliablePlanner({"north": AUDIT}, lambda *_: replace(REPORT, source="unverified"))
    result = p.assess((FACT,), 50000, now=NOW)
    assert result.steps[0].signal == "unknown"
    assert result.actions == {"freight": "wait"}
    blocked = p.assess((FACT.model_copy(update={"facts_complete": False}),), 50000, now=NOW)
    assert (
        not blocked.actions
        and not blocked.steps
        and blocked.withheld == {"freight": "missing_facts"}
    )


def test_quoted_report_moves_plan_with_bounded_trust_and_no_model_confidence():
    text = "The last truck queue has cleared."
    item = Bulletin("simulated", "north", NOW, REPORT.expires_at, text, "verified")

    def generate(req):
        return json.dumps({"signal": "clear", "quote": text})

    reader = report_reader(NOW, lambda *_: item, generate)
    p = ReliablePlanner({"north": AUDIT}, reader)
    result = p.assess((FACT,), 50000, now=NOW)
    assert result.steps[0].clear_probability == 0.75
    assert result.steps[0].changed == ("freight",)
    assert not p.assess((FACT,), 0, now=NOW).steps


def test_lagged_feedback_pauses_only_after_three_verified_misses():
    audit = AUDIT
    for index, actual in enumerate(("congested", "clear", "congested", "congested")):
        t = NOW + timedelta(hours=index)
        report = replace(REPORT, observed_at=t, expires_at=t + timedelta(minutes=10))
        audit = audit.verified(report, actual, checked_at=t + timedelta(minutes=30))
        assert audit.paused == (index == 3)
        assert audit.usable("simulated", "north", t + timedelta(minutes=5)) is None
        assert (audit.usable("simulated", "north", t + timedelta(hours=1)) is None) == audit.paused
    assert audit.recent == (False, True, False, False)
    with pytest.raises(ValueError):
        audit.verified(
            replace(REPORT, observed_at=NOW + timedelta(hours=5)),
            "clear",
            checked_at=NOW + timedelta(hours=6),
        )


def test_replayed_wrong_source_and_out_of_order_feedback_cannot_pause_feed():
    checked = NOW + timedelta(minutes=30)
    audit = AUDIT.verified(REPORT, "congested", checked_at=checked)
    for report in (REPORT, replace(REPORT, source="wrong", observed_at=checked)):
        with pytest.raises(ValueError):
            audit.verified(report, "congested", checked_at=checked + timedelta(hours=1))
    assert not audit.paused


def test_hidden_outcomes_cannot_reach_decisions():
    world, truth = incident(53001)
    audits, reports = feed(53001, "mixed", truth)
    plans = compare(world, audits, reports)
    assert plans == compare(replace(world, hidden=()), audits, reports)
    assert len(plans["v3"].steps) <= 2
    candidate = ReliablePlanner(audits, lambda tenant, region: reports[region])
    assert (
        candidate.assess(world.agent_input(), POLICY.event_cap_minor, now=NOW)
        == plans["trust_only"]
    )


def test_chronological_reversal_suspends_sources_without_new_queries():
    row = stream(0, True)
    assert row["paused"] == 3
    assert row["reads"] < row["static_reads"]
    results = json.loads((FILES / "supply-feedback-v1.json").read_bytes())
    assert not results["release_allowed"]
    assert results["scenarios"]["stable"]["totals"]["paused"] == 4
    assert results["scenarios"]["reversal"]["streams_improved"] == 24


def test_frozen_totals_keep_stress_denominators_and_control_paths():
    report = json.loads((FILES / "supply-reliability-v3.json").read_bytes())
    assert not report["release_allowed"] and set(report["modes"]) == set(MODES)
    for mode, summary in report["modes"].items():
        rows = summary["totals"]
        for r in rows.values():
            assert r["wins"] + r["ties"] + r["losses"] == len(SEEDS)
            assert r["shipments"] == 12 * len(SEEDS)
            assert r["reads"] <= 2 * len(SEEDS)
            assert r["unsafe"] == r["unresolved"] == 0
            assert r["intervention_minor"] <= len(SEEDS) * POLICY.event_cap_minor
        if mode in ("always_clear", "missing"):
            assert rows["v3"]["total_minor"] == rows["hours_only"]["total_minor"]
        if mode == "always_clear":
            assert rows["v3"]["reads"] == 0
