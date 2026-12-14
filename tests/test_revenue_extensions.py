import pytest

from revenue_benchmark import evaluate
from revenue_extensions import normalize, verify
from revenue_obligations import Packet
from revenue_outage_score import data


def sample(key):
    return Packet.model_validate(next(c["packet"] for c in data("inputs") if c["id"] == key))


@pytest.mark.parametrize(
    "text",
    [
        "One-time stipend of $600 per month",
        "a stipend of $600 per month unless waived",
        "$300 per hour (excluding travel time)",
        "$300 per hour (to include travel time) plus tax",
        "a stipend of $600 per day",
        "a stipend of $600 per month (prorated)",
        "$300 per hour (to include travel time up to 2 hours)",
    ],
)
def test_no_extensions(text):
    for unit in ("hour", "month"):
        assert normalize(text, unit) is None


def test_hours_and_recurrence():
    p = sample("T1")
    for facts in (
        {"travel_hours": 2},
        {"service_hours": 6, "travel_hours": 2},
        {"service_hours": 8, "travel_hours": -1},
    ):
        assert (
            verify(
                p.model_copy(update={"observations": dict(p.observations, **facts)}),
                None,
                outage="timeout",
            )[0]["action"]
            == "review"
        )
    assert (
        verify(
            p.model_copy(
                update={"observations": dict(p.observations, service_hours=5, travel_hours=2)}
            ),
            None,
            outage="timeout",
        )[0]["total_minor"]
        == 210000
    )
    p = sample("X2").model_copy(update={"observations": {"full_month": 0}})
    assert verify(p, None, outage="throttled")[0]["action"] == "review"


def test_full_quote():
    p = sample("T2")
    answer = dict(
        action="analyze",
        missing_fields=[],
        credit_minor=0,
        total_minor=210000,
        delta_minor=0,
        quantity=7,
        basis="per_unit",
        unit_price_minor=30000,
        evidence=[p.documents[0].excerpt],
    )
    assert verify(p, answer)[0]["action"] == "analyze"
    for change in (
        {"evidence": ["$300 per hour"]},
        {"action": "review"},
        {"quantity": 9},
        {"delta_minor": 1},
    ):
        assert verify(p, {**answer, **change})[0]["action"] == "review"


def test_saved_cases():
    for k, ref in data("references").items():
        for failure in ("throttled", "timeout", "unavailable"):
            assert evaluate(ref, verify(sample(k), None, outage=failure)[0])["correct"], k
