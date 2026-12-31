import json
from collections import Counter
from dataclasses import replace
from pathlib import Path

import pytest
from supply_chain.simulator import NOW

from supply_probe_study import (
    FRESH_DAYS,
    FRESH_MODES,
    History,
    audit,
    compare,
    loss_summary,
    losses,
)
from supply_trust import FeedbackPlanner
from supply_trust_comparison import RESTART_DAYS, RESTART_MODES
from supply_trust_study import HOURS, PROBE_ARMS, RESTART_PAIR, SHOCKS, simulate


@pytest.mark.parametrize("limit", [True, 0, 3, 1.5])
def test_invalid_limit_fails_before_reading(limit):
    with pytest.raises(ValueError, match="verification slots"):
        FeedbackPlanner({}, lambda *_: pytest.fail("unexpected read")).assess(
            (), 50000, now=NOW, max_probes=limit
        )


def test_prefix_fork_matches_original_and_checks_cannot_change_locked_actions():
    args = (888, "healthy", HOURS, ("missing",), 150000, 160000)
    log = {}
    counts = simulate(*args, policies=PROBE_ARMS, probe_log=log, idle_hours=9)
    reference = simulate(*args, policies=RESTART_PAIR, idle_hours=9)
    for key in reference:
        assert counts[key] == reference[key]
    h = History(counts, log)
    audit(h, "missing")
    two = log["missing", "restart"]
    one = log["missing", "one"]
    opening = log["missing", "opening"]
    assert len(two[0].probes) == 2 and one[0].probes == two[0].probes[:1]
    assert opening[0] == two[0]
    assert all(len(x.probes) <= 1 for x in opening[1:])
    assert all(a.plan == b.plan == c.plan for a, b, c in zip(one, two, opening, strict=True))
    assert {r["total_sim"] for r in compare([h], "healthy", "missing")} == {0}
    assert losses([h], "healthy", "missing") == []
    one[0] = replace(one[0], probes=(two[0].probes[-1],))
    with pytest.raises(ValueError, match="first probe"):
        audit(h, "missing")


def test_probe_ordering_is_independent_of_delivery_mode_order():
    def run(modes):
        trace = {}
        simulate(
            889,
            "one_region",
            10,
            modes,
            150000,
            160000,
            policies=PROBE_ARMS,
            probe_log=trace,
            idle_hours=9,
        )
        return trace

    assert run(("timely", "jitter")) == run(("jitter", "timely"))


def evidence(name):
    return json.loads(Path(f"docs/data/supply-probes-{name}.json").read_bytes())


def test_loss_summary_rejects_duplicates_and_excludes_details():
    row = dict(
        shock="healthy",
        delivery="jitter",
        seed=160010,
        accuracy_minor=100,
        two_minor=130,
        one_minor=100,
        changed_from_accuracy="shipment-5:wait>expedite",
    )
    assert loss_summary([row]) == [
        dict(shock="healthy", delivery="jitter", removed=1, reduced=0, unchanged=0, worse=0)
    ]
    with pytest.raises(ValueError):
        loss_summary([row, row])


def test_loss_ledger_matches_all_frozen_conditions():
    frozen = json.loads(Path("docs/data/supply-restart-v1.json").read_text())
    observed = Counter()
    for loss in evidence("losses"):
        key = loss["shock"], loss["delivery"]
        assert key not in observed
        observed[key] = sum(loss[k] for k in ("removed", "reduced", "unchanged", "worse"))
    for shock in SHOCKS:
        for mode in RESTART_MODES:
            assert observed[shock, mode] == frozen[shock][mode]["counts"]["restart"]["post_losses"]
    assert sum(observed.values()) == 680


@pytest.mark.parametrize(
    ("name", "modes", "days"),
    [("fresh", FRESH_MODES, FRESH_DAYS), ("replay", RESTART_MODES, RESTART_DAYS)],
)
def test_cost_and_probe_accounting(name, modes, days):
    rows = evidence(name)
    assert len(rows) == 5 * len(modes) * len(SHOCKS)
    for shock in SHOCKS:
        for mode in modes:
            changes = {}
            for row in rows:
                if (row["shock"], row["delivery"]) != (shock, mode):
                    continue
                pair = row["baseline"], row["candidate"]
                gain = int(row["gross_gain_minor"]) - int(row["gross_loss_minor"])
                assert gain / 100 == float(row["total_sim"])
                assert int(row["better"]) + int(row["worse"]) <= int(row["histories"]) == days
                assert int(row["wins"]) + int(row["losses"]) <= int(row["changed"]) <= 18 * days
                for policy, side in zip(pair, ("before", "after"), strict=True):
                    assert int(row["probes_" + side]) + int(row["reads_" + side]) <= 36 * days
                    if policy in ("accuracy", "one"):
                        assert int(row["seconds_" + side]) == 0
                    if policy == "opening":
                        assert int(row["seconds_" + side]) <= days
                changes[pair] = gain
            assert (
                changes["one", "restart"]
                == changes["one", "opening"] + changes["opening", "restart"]
            )
            assert (
                changes["accuracy", "restart"]
                == changes["accuracy", "one"] + changes["one", "restart"]
            )
