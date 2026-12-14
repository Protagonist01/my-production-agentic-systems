import json

import pytest

from revenue_benchmark import DATA, evaluate
from revenue_obligations import Packet
from revenue_obligations_run import checked
from revenue_rate_check import inspect_verified, verified_rate


@pytest.mark.parametrize(
    "text",
    [
        "Five hundred dollars ($550) per hour",
        "($500) per hour",
        "Two thousand five hundred dollars ($500) per hour",
        "Five hundred dollars ($500.01) per hour",
        "Fee $500 per month",
        "$500 per hour or $300 monthly",
        "CAD $500 per hour",
        "Fee $500 per hour per month",
        "Credit five hundred dollars ($500) per hour",
        "$500 per hour up to $900",
        "USD 50 per day",
        "Fee $500",
        "Fee $500 per hour if approved",
    ],
)
def test_uncertain_rate(text):
    assert verified_rate(text, "hour") is None


def test_rates():
    assert (
        verified_rate("Fee of twenty-five thousand dollars ($25,000) per month", "month") == 2500000
    )
    assert verified_rate("USD 15.50 per seat", "seat") == 1550


def test_replay():
    obs = json.loads((DATA / "revenue-obligations-observations-v5.json").read_bytes())
    refs = checked("references")
    for case in checked("inputs"):
        key = case["id"]
        p = Packet.model_validate(case["packet"])
        model = obs[key]["answer"]
        direct, hybrid, reason = inspect_verified(p, model)
        assert evaluate(refs[key], hybrid)["correct"], key
        assert evaluate(refs[key], direct)["correct"], key
        if key == "J3":
            assert reason == "unknown_trigger:active_users"
        if key in ("I1", "J1"):
            assert reason == "corrected_hourly_basis"
            for change in (
                dict(evidence=["$500"]),
                dict(total_minor=1),
                dict(delta_minor=0),
                dict(basis="unknown"),
                dict(quantity=1),
                dict(unit_price_minor=1),
            ):
                assert inspect_verified(p, {**model, **change})[1]["action"] == "review"


def test_paired_protocol(monkeypatch):
    import sqlite3

    import httpx

    from revenue_obligations_run import run_slots
    from revenue_rates_run import readback
    from revenue_rates_study import load, plan, score

    db = sqlite3.connect(":memory:")
    monkeypatch.setattr("revenue_obligations_run.time.sleep", lambda _: None)
    captured = []

    def fake(req):
        wire = json.loads(req.content)
        assert wire["provider"]["allow_fallbacks"] is False
        assert not any(wire["provider"]["max_price"].values())
        assert "expected_" not in req.content.decode()
        captured.append(wire)
        return httpx.Response(503)

    with httpx.Client(transport=httpx.MockTransport(fake)) as client:
        run_slots(db, client, "fake", plan(), "revenue_rates_v6")
        with pytest.raises(sqlite3.IntegrityError):
            run_slots(db, client, "fake", plan(), "revenue_rates_v6")
    assert len(captured) == 12
    records = readback(db)
    report = score(records)
    assert report["scores"]["model"]["observed"] == 0
    assert report["scores"]["hybrid"]["exact_discrepancy_minor"] == 0
    records["M1"]["request_pin"] = "wrong"
    with pytest.raises(ValueError):
        score(records)
    refs = load("references")
    assert [refs[f + "1"]["expected_total_minor"] for f in "MNOPQR"] == [
        35000 * 7,
        1200000,
        40000 * 9,
        27500 * 8,
        1200000,
        750000,
    ]
    assert [k for k, r in refs.items() if r["expected_delta_minor"] == 0] == ["M2", "N2", "O2"]
    assert not set(load("sources").values()).intersection(checked("sources").values())


def test_throttle_continuation(monkeypatch):
    import sqlite3

    import httpx

    from revenue_rates_continue import remaining
    from revenue_rates_run import readback
    from revenue_rates_study import load, plan

    db = sqlite3.connect(":memory:")
    db.execute(
        "CREATE TABLE revenue_rates_v6 (slot INTEGER PRIMARY KEY, digest TEXT UNIQUE, result TEXT)"
    )
    for slot, row in enumerate(load("observations").values(), 1):
        db.execute(
            "INSERT INTO revenue_rates_v6 VALUES(?,?,?)",
            (slot, row["request_pin"], json.dumps(row)),
        )
    db.commit()
    captured = []

    def fake(req):
        captured.append(json.loads(req.content))
        return httpx.Response(429)

    with httpx.Client(transport=httpx.MockTransport(fake)) as client:
        for _ in range(10):
            remaining(db, client, "fake")
    assert captured == plan()[4:]
    assert len(readback(db)) == 12


def test_six_slot_checkpoint():
    from revenue_rates_study import load, score

    records = load("observations-6")
    assert [r["http"] for r in records.values()] == [200] * 3 + [429] * 3
    report = score(records)
    assert report == load("results-6")
    for arm, amount in zip(
        ("prior_rules", "rules", "model", "prior_hybrid", "hybrid"),
        (262000, 454000, 169000, 0, 120000),
        strict=True,
    ):
        s = report["scores"][arm]
        assert s["discrepancy_minor"] == 578000
        assert s["exact_discrepancy_minor"] == amount
        assert not s["wrong_financial_outputs"]
    assert report["scores"]["hybrid"]["correct_deferrals"] == 3
    assert report["scores"]["hybrid"]["correct_clean_invoices"] == []
