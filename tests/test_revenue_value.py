import json
import sqlite3

import httpx
import pytest

from revenue_value import historical
from revenue_value_study import execute, load, pin, plan, score


def test_paired_history():
    r = historical()
    assert r == load("history")
    assert r["v5"]["verified_review_leads"] == ["K1", "K2", "L1"]
    assert not r["v5"]["correct_beyond_both"]
    assert not r["v6_answered"]["correct_beyond_both"]
    outage = r["v7_outage"]["scores"]["hybrid"]
    assert outage["correct"] == 16
    assert outage["exact_discrepancy_minor"] == 517000
    assert not outage["wrong_outputs"]


def test_reference_arithmetic():
    refs = load("references")
    assert [r["expected_total_minor"] for r in refs.values()] == [
        (43 - 35) * 10000,
        min((68 - 35) * 10000, 250000),
        0,
        min(12 * 17500, 140000),
        min(15 * 6 * 17500, 1400000),
        None,
        5 * 64000,
        None,
        None,
        8 * 22500,
        8 * 25000,
        None,
    ]
    r = score({})
    assert load("baselines") == {a: r["scores"][a] for a in ("rules", "broader_rules")}
    assert r["scores"]["model"]["observed"] == 0


def test_incremental_lead_is_never_a_financial_output():
    c = load("inputs")[0]
    answer = dict(
        action="analyze",
        missing_fields=[],
        basis="per_unit",
        credit_minor=0,
        unit_price_minor=10000,
        quantity=43,
        total_minor=80000,
        delta_minor=20000,
        evidence=[c["packet"]["documents"][0]["excerpt"]],
    )
    rec = {"answer": answer, "http": 200, "cost": 0, "request_pin": pin(plan()[0])}
    report = score({"A1": rec})
    assert report["correct_beyond_both"] == ["A1"]
    assert not report["scores"]["hybrid"]["outputs"]
    for edit in (dict(evidence=["$100.00"]), dict(unit_price_minor=1), dict(total_minor=430000)):
        r = score({"A1": dict(rec, answer={**answer, **edit})})
        assert not r["correct_beyond_both"]
        assert not r["scores"]["hybrid"]["outputs"]
    with pytest.raises(ValueError):
        score({"A1": dict(rec, request_pin="wrong")})


def test_budget_and_no_retry(monkeypatch):
    monkeypatch.setattr("revenue_value_study.time.sleep", lambda seconds: None)
    calls = []

    def fake(request):
        obj = json.loads(request.content)
        assert not obj["provider"]["allow_fallbacks"] and not any(
            obj["provider"]["max_price"].values()
        )
        assert obj["model"].endswith(":free")
        assert "expected_" not in request.content.decode()
        assert "rate times quantity" not in obj["messages"][0]["content"]
        calls.append(obj)
        return httpx.Response(429)

    with (
        sqlite3.connect(":memory:") as db,
        httpx.Client(transport=httpx.MockTransport(fake)) as client,
    ):
        r = execute(db, client, "fake")
        assert r["A1"]["http"] == 429
        with pytest.raises(ValueError):
            execute(db, client, "fake")
        assert calls == plan()[:1]
        assert db.execute("SELECT count(*) FROM revenue_value_v8").fetchone()[0] == 1


def test_twelve_slots_once(monkeypatch):
    monkeypatch.setattr("revenue_value_study.time.sleep", lambda seconds: None)
    from revenue_terms import Terms

    response = Terms(
        action="review",
        missing_fields=[],
        basis="unknown",
        unit_price_minor=None,
        quantity=None,
        credit_minor=None,
        total_minor=None,
        delta_minor=None,
        evidence=[],
    )
    monkeypatch.setattr("revenue_value_study.decode", lambda body: response)
    calls = []

    def fake(request):
        calls.append(json.loads(request.content))
        return httpx.Response(200, json={"ok": True})

    with (
        sqlite3.connect(":memory:") as db,
        httpx.Client(transport=httpx.MockTransport(fake)) as client,
    ):
        r = execute(db, client, "fake")
        assert r == execute(db, client, "fake")
        assert calls == plan()
        assert score(r)["attempts"] == 12
        assert score(r)["scores"]["hybrid"]["outputs"] == []


def test_conditional_baseline_ablation():
    from revenue_commercial import Facts, applicable
    from revenue_commercial_run import checked
    from revenue_commercial_score import DATA
    from revenue_commercial_score import score as archived_score

    saved = json.loads((DATA / "revenue-commercial-observations-v4.json").read_bytes())
    scores = archived_score(saved)["scores"]
    assert (
        scores["hybrid"]["exact_discrepancy_minor"] - scores["rules"]["exact_discrepancy_minor"]
        == 240000
    )
    assert scores["model"]["incorrect_financial_outputs"] == ["E2", "F2", "H2"]
    refs = checked("references")
    gained = []
    for c in checked("inputs"):
        key = c["id"]
        if (
            key in scores["rules"]["wrong_or_missing"]
            and key not in scores["hybrid"]["wrong_or_missing"]
        ):
            facts = Facts(**c["facts"])
            price = applicable(c["schedule"], facts)
            assert price * facts.quantity == refs[key]["expected_total_minor"]
            gained.append(key)
    assert gained == ["G1", "G2", "G3"]
