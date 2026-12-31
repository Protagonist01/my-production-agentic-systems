import json
from dataclasses import replace
from datetime import timedelta
from itertools import product
from pathlib import Path

import pytest
from supply_chain.action_contracts import POLICY, Shipment, options
from supply_chain.simulator import NOW, allocate

from supply_adaptive import Observation, plan, planner, value
from supply_adaptive_study import mixed, study
from supply_report_pilot import REPORTS, replay, trial
from supply_reports import Bulletin, interpret, report_reader


def fact(region="north", **changes):
    values = dict(
        tenant_id="demo",
        shipment_id=region,
        region=region,
        estimated_delay_hours=10,
        observed_at=NOW,
        expires_at=NOW + timedelta(minutes=10),
    )
    return Shipment(**{**values, **changes})


def clear(tenant, region):
    return Observation(tenant, region, NOW, NOW + timedelta(minutes=5), "clear")


def test_agent_replans_after_report_and_stops_when_information_is_useless():
    s = fact()
    assert allocate((s,)) == {"north": "reroute"}
    assert planner()((s,), 50000, now=NOW) == {"north": "wait"}
    decision = plan((s,), 50000, now=NOW, read=clear)
    assert decision.actions == {"north": "expedite"}
    assert decision.steps[0].changed == ("north",)
    assert not plan((s,), 1000, now=NOW, read=clear).steps
    assert not plan((fact(capacity=0),), 50000, now=NOW, read=clear).steps
    # Once the first positive report uses the only slot, a second cannot help.
    assert len(plan((s, fact("south")), 2000, now=NOW, read=clear).steps) == 1
    assert len(plan((s, fact("west"), fact("east")), 50000, now=NOW, read=clear).steps) == 2


@pytest.mark.parametrize(
    "change",
    [
        {"region": "west"},
        {"tenant": "other"},
        {"expires_at": NOW},
        {"observed_at": NOW + timedelta(minutes=1)},
    ],
)
def test_untrusted_report_cannot_revise_plan(change):
    result = plan((fact(),), 50000, now=NOW, read=lambda *args: replace(clear(*args), **change))
    assert result.steps[0].signal == "unknown" and result.actions == {"north": "wait"}


def test_ineligible_no_tool_no_money_and_invalid_scope():
    def forbidden(*args):
        pytest.fail("must not probe")

    assert plan((fact(facts_complete=False),), 50000, now=NOW, read=forbidden).withheld == {
        "north": "missing_facts"
    }
    with pytest.raises(ValueError):
        plan((fact(), fact("south", tenant_id="other")), 50000, now=NOW)
    with pytest.raises(ValueError):
        plan((fact(), fact()), 50000, now=NOW)


@pytest.mark.parametrize("budget", [0, 2000, 8000, 10000, 50000])
def test_same_portfolio_objective_as_exhaustive_search(budget):
    facts = mixed(9)[0].agent_input()[:5]
    choices = [options(s, NOW) for s in facts]
    result = plan(facts, budget, now=NOW)

    def score(row):
        return sum(value(s, opt, "unknown") for s, opt in zip(facts, row, strict=True))

    feasible = [row for row in product(*choices) if sum(o.cost_minor for o in row) <= budget]
    selected = [
        next(o for o in opts if o.action == result.actions[s.shipment_id])
        for opts, s in zip(choices, facts, strict=True)
    ]
    assert sum(o.cost_minor for o in selected) <= budget
    assert score(selected) == max(map(score, feasible))


def test_language_model_only_supplies_literal_scoped_evidence():
    def answer(req):
        assert not req.tools and req.messages[-1].content == REPORTS[0]
        return json.dumps({"signal": "clear", "quote": REPORTS[0]})

    assert trial(REPORTS[0], answer) == ("clear", "expedite")
    assert trial(REPORTS[1], lambda r: json.dumps({"signal": "clear", "quote": "fake"})) == (
        "unknown",
        "wait",
    )
    with pytest.raises(ValueError):
        interpret(REPORTS[0], json.dumps({"signal": "clear", "quote": REPORTS[0], "price": 1}))

    def timeout(req):
        raise TimeoutError()

    assert trial(REPORTS[1], timeout) == ("unknown", "wait")
    stale = Bulletin("demo", "north", NOW - timedelta(hours=1), NOW, "do not export")
    assert report_reader(NOW, lambda *args: stale, lambda r: pytest.fail())("demo", "north") is None


def test_offline_replay_counts_the_outage_even_when_expected_signal_is_unknown():
    rows = replay()
    assert len(rows) == 12
    assert sum(row[0] == "match" for row in rows) == 11
    assert rows[5] == ("HTTP 503", "unknown", "unknown", "wait")
    assert rows[8] == ("match", "unknown", "unknown", "wait")


def test_shadow_comparison_reproduces_all_rows_without_dispatch():
    report = study()
    assert report == json.loads(Path("docs/data/supply-adaptive-v2.json").read_bytes())
    for key in ("mixed", "no_feed", "inverted", "legacy", "flat"):
        row = report[key]["agent"]
        assert row["wins"] + row["ties"] + row["losses"] == row["incidents"]
        assert row["unsafe"] == row["missing_eligible"] == 0
        assert row["reads"] <= 2 * row["incidents"]
        assert row["intervention_minor"] <= POLICY.event_cap_minor * row["incidents"]
    assert report["no_feed"]["agent"]["total_minor"] == report["mixed"]["revised"]["total_minor"]
    assert report["flat"]["agent"]["losses"] > 0
