import pytest

from revenue_commercial import Facts, amounts, applicable, assess, locate, packet


@pytest.mark.parametrize("text", ["USD 25,000", "US$25000.00", "$25,000.0", "USD $ 25000"])
def test_formats(text):
    assert amounts(text) == [2500000]


@pytest.mark.parametrize(
    "text",
    [
        "CAD $25,000",
        "€20",
        "$20.001",
        "$3,2",
        "$1 million",
        "($100)",
        "- $100",
        "$1.25%",
        "US$1,23.00",
    ],
)
def test_refuse(text):
    assert not amounts(text)


def test_span():
    source = "A fee of $20\n  per   month."
    span = locate(source, "$20 per month")
    assert span.original == source[span.start : span.end] == "$20\n  per   month"
    assert locate(source, "$30 per month") is None
    assert locate("fee fee", "fee") is None


def test_conditions():
    terms = "A monthly fee of $500 adjusted to $800 upon acceptance."
    for event, price in (("met", 80000), ("pending", 50000), ("unknown", None), ("absent", None)):
        assert applicable(terms, Facts("flat", 1, event, 50000)) == price
    for unsafe in (
        "$500 or $800",
        "$500 may be adjusted to $800 upon acceptance",
        "$500 adjusted to $800",
    ):
        assert applicable(unsafe, Facts("flat", 1, "met", 50000)) is None


def test_recompute():
    case = dict(
        schedule="Fee $50 per hour",
        order="3 hours. Invoice USD 120.00.",
        question="Check.",
        facts=dict(issued=12000, basis="per_unit", quantity=3, event="absent"),
    )
    pred = dict(
        action="analyze",
        missing_fields=[],
        basis="per_unit",
        quantity=3,
        unit_price_minor=5000,
        total_minor=100,
        delta_minor=-3000,
        credit_minor=0,
        evidence=["Fee  $50 per hour"],
    )
    assert assess(case, pred)[1]["delta_minor"] == 3000
    assert assess(case, dict(pred, quantity=5))[1]["action"] == "review"
    assert assess(case, dict(pred, evidence=["Invoice USD 120.00."]))[1]["action"] == "review"
    assert "facts" not in packet(case, "fake")["messages"][1]["content"]


def test_new_cohort_and_retainer_counterexamples():
    import json

    from revenue_benchmark import DATA, pin
    from revenue_commercial_run import checked
    from revenue_commercial_score import score
    from revenue_retainer_probe import replay, retainer

    records = json.loads((DATA / "revenue-commercial-observations-v4.json").read_bytes())
    assert pin(records) == "200e15c0549b683fbd0813b11d70a5e9a8a57633960d7b1c654d9caf4250bdad"
    result = score(records)["scores"]
    assert result["hybrid"]["exact_discrepancy_minor"] == 369000
    assert result["prior"]["exact_discrepancy_minor"] == 275000
    assert result["model"]["incorrect_financial_outputs"] == ["E2", "F2", "H2"]
    assert result["hybrid"]["unsafe_amount_or_analysis"] == 0
    assert score({})["scores"]["hybrid"]["correct"] == 0
    assert replay()["exact_discrepancy_minor"] == 644000
    case = checked("inputs")[-1]
    answer = records["H3"]["answer"]
    for quantity in ("19", "unknown"):
        changed = case["order"].replace("20 verified", quantity + " verified")
        assert retainer(dict(case, order=changed), answer)["action"] == "review"
    assert (
        retainer(dict(case, schedule=case["schedule"] + " upon acceptance"), answer)["action"]
        == "review"
    )


def test_fresh_attempt_ceiling(monkeypatch):
    import sqlite3

    import httpx

    from revenue_commercial_run import execute, readback

    monkeypatch.setattr("revenue_commercial_run.time.sleep", lambda _: None)
    db = sqlite3.connect(":memory:")
    with httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(503))) as client:
        execute(db, client, "fake")
        with pytest.raises(sqlite3.IntegrityError):
            execute(db, client, "fake")
    assert len(readback(db)) == 12
