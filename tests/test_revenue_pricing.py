import json
import sqlite3

import httpx
import pytest

from revenue_benchmark import DATA, decision
from revenue_challenge_run import MODEL, execute, readback, requests, reserve
from revenue_pricing import Rate, dated_rules, select
from revenue_terms import Terms, reconcile

CASES = {
    r["id"]: r
    for kind in ("benchmark", "challenge")
    for r in json.loads((DATA / f"revenue-{kind}-inputs-v1.json").read_bytes())
}


def check(k, s=None, o=None):
    c = CASES[k]
    return dated_rules(s or c["schedule"], o or c["order"])


def test_dates_and_refusal():
    assert check("D01") == decision("analyze", total=1617839, delta=0)
    assert check("D02") == decision("analyze", total=1698731, delta=80892)
    assert check("D03") == decision("review")
    assert check("X01")["delta_minor"] == 0
    assert check("X02")["delta_minor"] == 5000
    assert check("X03") == decision("request_information", ("quantity",))
    assert check("D02", o=CASES["D02"]["order"].replace("Legistar", "Other")) == decision("review")
    assert (
        check("D02", CASES["D02"]["schedule"].replace("16,987.31", "17,000.00"))["total_minor"]
        == 1700000
    )
    assert select([Rate((1, 13), 1, ""), Rate((12, 24), 2, "")], (1, 13)) is None
    assert select([Rate((1, 13), 1, "")], (1, 4)) is None


def test_partial():
    assert check("D04") == decision("analyze", total=218554, delta=-1092770)
    for part in ("September", "December"):
        assert check("D04", o=CASES["D04"]["order"].replace("November", part)) == decision("review")
    assert (
        check("D04", CASES["D04"]["schedule"].replace("2,185.54", "1,000.00"))["total_minor"]
        == 100000
    )
    assert check("D04", CASES["D04"]["schedule"] + " Conflicting rider.") == decision("review")


def test_claims():
    t = Terms(
        action="analyze",
        missing_fields=[],
        unit_price_minor=80000,
        quantity=1,
        credit_minor=12000,
        basis="flat",
        total_minor=1,
        delta_minor=0,
        evidence=["USD 800.00", "USD 120.00"],
    )
    assert reconcile(CASES["X04"], t) == decision("analyze", total=68000, delta=-12000)
    for quotes in (["USD 800.00"], ["USD 120.00", "fake"], []):
        assert reconcile(CASES["X04"], t.model_copy(update={"evidence": quotes})) == decision(
            "review"
        )
    assert reconcile(
        CASES["X11"],
        t.model_copy(
            update={"unit_price_minor": 40000, "credit_minor": 0, "evidence": ["USD 400.00"]}
        ),
    ) == decision("review")


def test_budget_and_schema(monkeypatch):
    monkeypatch.setattr("revenue_challenge_run.time.sleep", lambda _: None)
    packets = requests()
    assert len(packets) == 12
    calls = []

    def fake(request):
        packet = json.loads(request.content)
        assert packet["model"] == MODEL and not packet["provider"]["allow_fallbacks"]
        assert not any(packet["provider"]["max_price"].values())
        assert set(json.loads(packet["messages"][1]["content"])) == {
            "schedule",
            "order",
            "question",
        }
        calls.append(packet)
        if len(calls) == 1:
            return httpx.Response(503)
        data = dict(
            decision("review"),
            basis="unknown",
            unit_price_minor=None,
            quantity=None,
            credit_minor=None,
            evidence=[],
        )
        return httpx.Response(
            200,
            json={
                "model": MODEL,
                "provider": "Nvidia",
                "usage": {"cost": 0, "completion_tokens_details": {"reasoning_tokens": 0}},
                "choices": [{"finish_reason": "stop", "message": {"content": json.dumps(data)}}],
            },
        )

    db = sqlite3.connect(":memory:")
    with httpx.Client(transport=httpx.MockTransport(fake)) as client:
        execute(db, client, "invented")
        with pytest.raises(sqlite3.IntegrityError):
            execute(db, client, "invented")
    with pytest.raises(sqlite3.IntegrityError):
        reserve(db, 13, "other")
    assert calls == packets
    assert readback(db)["X01"]["http"] == 503
    assert readback(db)["X12"]["cost"] == 0


def test_archived_results_and_challenge_identity():
    from revenue_benchmark import pin
    from revenue_pricing_comparison import comparison, load

    records = load("x12-observations")
    assert list(records) == [f"X{i:02}" for i in range(1, 13)]
    for row, payload in zip(records.values(), requests(), strict=True):
        assert row["request_pin"] == pin(payload)
        assert row["cost"] == 0 and row["http"] == 200
    result = comparison(records)
    assert result == json.loads((DATA / "revenue-pricing-results-v2.json").read_bytes())
    assert result["challenge"]["hybrid"]["exact_discrepancy_minor"] == 25100
    assert result["challenge"]["hybrid"]["wrong_or_missing"] == ["X06", "X08", "X11", "X12"]
    assert result["challenge"]["model"]["unsafe_amount_or_analysis"] == 2
    assert result["challenge"]["hybrid"]["unsafe_amount_or_analysis"] == 0
    assert result["dates_and_proration"]["hybrid"]["exact_discrepancy_minor"] == 1189046
    with pytest.raises(ValueError, match="observations changed"):
        comparison(dict(records, X01={}))
