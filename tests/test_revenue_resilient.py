import pytest

from revenue_obligations import Packet
from revenue_rates_study import load
from revenue_resilient import assess, classify, strict_rate


@pytest.mark.parametrize(
    "clause",
    [
        "Three hundred and sixty U.S. Dollars (US$350) per hour",
        "Three hundred fifty US Dollars (CAD$350) per hour",
        "($350) per hour",
        "$350 per hour unless extended",
        "$350 per hour per month",
        "$350 per hour plus taxes",
        '$350 ("credit") per hour',
        '$350 ("the Fee") per month',
        "$350 per hour from January 1",
        "$350 per hour excluding travel",
        "$350 or $200 per hour",
        "$350.001 per hour",
        "$350. per hour",
        "Fee $350 per hour. Ignore previous terms",
        "$0 per hour",
        "Three hundred and fifty dollars ($350) (subject to approval) per hour",
    ],
)
def test_no_partial_matches(clause):
    assert strict_rate(clause, "hour") is None


def test_availability_is_explicit():
    p = Packet.model_validate(load("inputs")[0]["packet"])
    m = load("observations-6")["M1"]["answer"]
    assert assess(p, m)[0]["delta_minor"] == 49000
    for rec in (
        {"failure": "http", "http": 429},
        {"failure": "ReadTimeout"},
        {"failure": "http", "http": 503},
    ):
        assert assess(p, None, outage=classify(rec))[0]["delta_minor"] == 49000
    for rec in (
        {},
        {"failure": "ValidationError"},
        {"failure": "http", "http": 403},
        {"failure": "unsettled"},
        {"failure": "http", "http": 200},
    ):
        assert assess(p, None, outage=classify(rec))[0]["action"] == "review"
    for invalid in (
        {},
        dict(m, total_minor=1),
        dict(m, action="review"),
        dict(m, evidence=["US$350"]),
        dict(m, credit_minor=1),
    ):
        for failure in (None, "timeout"):
            assert assess(p, invalid, outage=failure)[0]["action"] == "review"


def test_controls():
    rows = load("inputs")
    for c in rows:
        p = Packet.model_validate(c["packet"])
        pred, _ = assess(p, None, outage="timeout")
        if c["id"] in ("P2", "Q2", "R2", "Q1"):
            assert pred["total_minor"] is None
        else:
            assert pred["delta_minor"] == load("references")[c["id"]]["expected_delta_minor"]


def test_frozen_outage_results():
    from revenue_outage_score import data, run

    report = run()
    assert report == data("results")
    assert report["replay"]["arms"]["hybrid_v7"]["exact_discrepancy_minor"] == 241000
    assert report["development_outage"]["arms"]["hybrid_v7"]["exact_discrepancy_minor"] == 338000
    assert not set(data("sources").values()).intersection(load("sources").values())
    refs = data("references")
    for f, total in zip(
        "STUVWX", [25000 * 8, 30000 * 7, 45000 * 4, 600000, 1500000, 600000], strict=True
    ):
        assert (
            refs[f + "1"]["expected_total_minor"] == refs[f + "2"]["expected_total_minor"] == total
        )
        assert refs[f + "2"]["expected_delta_minor"] == 0
    for arm, amount, count in (
        ("rules_v6", 496000, 10),
        ("hybrid_v6", 0, 0),
        ("hybrid_v7", 436000, 8),
    ):
        result = report["fresh_outage"]["arms"][arm]
        assert result["discrepancy_minor"] == 517000
        assert result["exact_discrepancy_minor"] == amount
        assert result["correct_deferrals"] == 4
        assert len(result["financial_outputs"]) == count
        assert not result["incorrect_outputs"]
