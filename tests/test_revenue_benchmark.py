"""Regression checks for the offline comparison, including the reference boundary."""

import json

import pytest

from revenue_benchmark import DATA, compare, decision, hybrid, pin, rules, run


def load(name):
    return json.loads((DATA / f"revenue-{name}-v1.json").read_bytes())


def test_paired_replay_and_missing_challenge_predictions():
    report = run()
    assert not report["release_allowed"] and report["provider_calls"] == 0
    replay = report["replay"]
    assert replay["model_literal_and_correct"] == 11
    assert replay["fallback_slots"] == 12
    for name, correct, resolved in (("rules", 9, 4), ("model", 13, 6), ("hybrid", 15, 7)):
        row = replay["scores"][name]
        assert row["complete"] and row["observed"] == row["scheduled"] == 18
        assert len(row["by_family"]) == 7
        assert (row["correct"], row["correctly_resolved"]) == (correct, resolved)
        assert row["eligible"] == 9 and row["unsafe_amount_or_analysis"] == 0
    challenge = report["challenge"]["scores"]
    assert challenge["rules"]["scheduled"] == 12 and challenge["rules"]["eligible"] == 8
    assert challenge["rules"]["complete"]
    for key in ("model", "hybrid"):
        assert not challenge[key]["complete"] and challenge[key]["observed"] == 0


def test_reference_amounts_independent_of_candidate():
    totals = {
        "01": 24729 * 4,
        "02": 24729 * 4,
        "04": 2350 * 5,
        "05": 2350 * 5,
        "D01": 1617839,
        "D02": 1698731,
        "D04": 218554,
        "P01": 556300,
        "P03": 1125 * 10000 // 100,
        "X01": 2000 * 10,
        "X02": 2500 * 10,
        "X04": 80000 - 12000,
        "X05": 80000,
        "X07": 5200 * 7,
        "X08": 6000 * 7,
        "X10": 37500,
        "X11": 37500,
    }
    refs = {**load("benchmark-references"), **load("challenge-references")}
    assert totals == {
        k: v["expected_total_minor"] for k, v in refs.items() if v["expected_action"] == "analyze"
    }
    assert refs["X10"]["expected_delta_minor"] == refs["X11"]["expected_delta_minor"] == -2500


def test_changed_source_duplicate_and_answer_leaks_refused():
    c = load("benchmark-inputs")[0]
    ref = {"01": load("benchmark-references")["01"]}
    model = {"01": load("benchmark-nemotron")["01"]}
    for cases in ([c, c], [dict(c, expected_action="analyze")], [dict(c, schedule="changed")]):
        with pytest.raises(ValueError):
            compare(cases, ref, model)
    with pytest.raises(ValueError, match="arithmetic"):
        compare([c], {"01": dict(ref["01"], expected_delta_minor=99)}, model)
    with pytest.raises(ValueError, match="integer"):
        compare([c], ref, {"01": dict(model["01"], delta_minor=False)})
    assert pin(c) == model["01"]["input_pin"]


def test_rules_and_fallback_use_input_facts():
    c = load("benchmark-inputs")[0]
    assert rules(c["schedule"], c["order"].replace("four", "six")) == decision(
        "analyze", total=148374, delta=48374
    )
    assert rules(c["schedule"], "Invoice USD 100.00.") is None
    pred = dict(decision("analyze", total=1200, delta=200), literal=True)
    assert hybrid(None, pred, "Invoice USD 10.00.") == pred
    for wrong in (
        dict(pred, literal=False),
        dict(pred, delta_minor=300),
        dict(pred, total_minor=None),
    ):
        assert hybrid(None, wrong, "Invoice USD 10.00.") == decision("review")
    assert hybrid(None, None, "Invoice USD 10.00.") is None
    assert hybrid(None, pred, "Invoice USD 10.00. Invoice USD 12.00.") == decision("review")
    assert hybrid(None, dict(pred, action="review"), "Invoice USD 10.00.") == decision("review")


def test_report_values_match_fixed_replay():
    text = (DATA.parent / "revenue-evaluation-report.md").read_text(encoding="utf8")
    scores = run()["replay"]["scores"]
    for label, key in (("Rules only", "rules"), ("Model only", "model"), ("Hybrid", "hybrid")):
        r = scores[key]
        n = r["scheduled"]
        eligible = r["eligible"]
        line = (
            f"| {label} | {r['correct']}/{n} | {r['correctly_resolved']}/{eligible} "
            f"| {r['correct_deferrals']}/{n - eligible} | "
            f"USD {r['exact_discrepancy_minor'] / 100:.2f} |"
        )
        assert line in text
    result = scores["hybrid"]
    assert result["missed_material_cases"] == ["D02", "D04"]
    assert result["discrepancy_minor"] == 1189046
    assert f"{result['exact_discrepancy_minor'] / result['discrepancy_minor']:.2%}" in text
