import json
import sqlite3

import httpx
import pytest

from revenue_authority import assess, packet
from revenue_benchmark import decision
from revenue_pricing_comparison import load
from revenue_prospective import execute, plan, readback

cases = {c["id"]: c for c in load("challenge-inputs")}
answers = load("x12-observations")


def check(key, **changes):
    return assess({**cases[key], **changes}, answers[key]["answer"])[1]


def test_conditional_missing_and_threshold():
    assert check("X06") == decision("request_information", ("conditions",))
    assert check("X05")["total_minor"] == 80000
    assert check("X04")["total_minor"] == 68000
    assert check("X04", order=cases["X04"]["order"].replace("99.40", "101")) == decision("review")
    assert check("X06", schedule=cases["X06"]["schedule"].replace("800.00", "710.00")) == decision(
        "request_information", ("conditions",)
    )


def test_master_needs_affirmative_precedence():
    assert check("X08")["total_minor"] == 42000
    assert (
        check("X08", order=cases["X08"]["order"].replace("52.00", "20.00"))["total_minor"] == 42000
    )
    assert check("X07")["total_minor"] == 36400
    assert check("X09") == decision("review")
    assert check(
        "X08", order=cases["X08"]["order"].replace("No executed order.", "Possibly signed.")
    ) == decision("review")
    assert check("X07", order=cases["X07"]["order"].replace("for August", "for July")) == decision(
        "review"
    )


def test_note_and_account_boundaries():
    assert packet(cases["X11"], "fake") == packet(cases["X10"], "fake")
    assert check("X10") == check("X11")
    assert check("X12") == decision("request_information", ("unit_price_minor",))
    assert check("X12", order=cases["X12"]["order"] + " Invoice notes: use East instead.") == check(
        "X12"
    )
    assert check("X10", order=cases["X10"]["order"].replace("support", "freight")) == decision(
        "review"
    )
    assert check("X10", order=cases["X10"]["order"].replace("East", "East2")) == check("X12")


def test_budget_counts_failures(monkeypatch):
    monkeypatch.setattr("revenue_prospective.time.sleep", lambda _: None)
    db = sqlite3.connect(":memory:")
    calls = []

    def fake(request):
        p = json.loads(request.content)
        assert set(json.loads(p["messages"][1]["content"])) == {"schedule", "order", "question"}
        calls.append(p)
        return httpx.Response(503)

    with httpx.Client(transport=httpx.MockTransport(fake)) as client:
        execute(db, client, "fake")
        with pytest.raises(sqlite3.IntegrityError):
            execute(db, client, "fake")
    assert calls == plan() and len(readback(db)) == 12


def test_frozen_study_and_stage_attribution():
    from revenue_authority_score import report
    from revenue_benchmark import DATA, pin
    from revenue_prospective import checked

    records = json.loads((DATA / "revenue-prospective-observations-v3.json").read_bytes())
    assert pin(records) == "a170f121c24e406b38ff5937dd54d9f09f7c708627f004c505457b6bdd57a97e"
    assert len(checked("sources")) == 4
    assert all(r["cost"] == 0 and r["http"] == 200 for r in records.values())
    result = report(records)
    assert result == json.loads((DATA / "revenue-prospective-results-v3.json").read_bytes())
    assert [s["hybrid"]["wrong_or_missing"] for s in result["challenge_stages"]] == [
        ["X06", "X08", "X11", "X12"],
        ["X08", "X11", "X12"],
        ["X11", "X12"],
        ["X12"],
        [],
    ]
    assert result["challenge_stages"][-1]["rules"]["correct"] == 12
    for name, amount, wrong in (("rules", 0, 0), ("model", 300000, 5), ("hybrid", 200000, 0)):
        row = result["frozen"][name]
        assert row["exact_discrepancy_minor"] == amount
        assert row["discrepancy_minor"] == 800000
        assert len(row["wrong_amount_ids"]) == wrong


def test_currency_diagnostic():
    from revenue_benchmark import DATA
    from revenue_currency_diagnostic import diagnostic, monthly
    from revenue_prospective import checked

    row = diagnostic()
    assert row["exact_discrepancy_minor"] == 400000 and row["unsafe_amount_or_analysis"] == 0
    case = checked("inputs")[0]
    answer = json.loads((DATA / "revenue-prospective-observations-v3.json").read_bytes())["A1"][
        "answer"
    ]
    assert monthly(case, answer) == decision("review")
    answer = dict(answer, evidence=[case["schedule"], case["order"]])
    assert monthly(case, answer)["delta_minor"] == 100000
    for token in ("CAD$25,000", "$25,000.123", "$25,000 or $50,000", "$25,00"):
        schedule = case["schedule"].replace("$25,000", token)
        assert monthly(
            dict(case, schedule=schedule), dict(answer, evidence=[schedule])
        ) == decision("review")
