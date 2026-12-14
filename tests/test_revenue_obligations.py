import pytest

from revenue_benchmark import decision
from revenue_obligations import Packet, inspect_line, request


def base():
    return dict(
        document="base",
        line="service",
        unit="hour",
        excerpt="Fee $50 per hour",
        signed=True,
        start=1,
    )


def line(*docs, obs=10):
    return Packet(
        line="service",
        period=2,
        unit="hour",
        quantity=3,
        issued_minor=14000,
        observations={} if obs is None else {"users": obs},
        documents=list(docs),
    )


def rider(**updates):
    return {
        **base(),
        "document": "r1",
        "replaces": "base",
        "excerpt": "Fee $60 per hour",
        "when": dict(fact="users", operator="at_least", threshold=10),
        **updates,
    }


def test_threshold_and_missing():
    assert inspect_line(line(base(), rider(), obs=9), None)[0]["total_minor"] == 15000
    assert inspect_line(line(base(), rider()), None)[0]["total_minor"] == 18000
    assert inspect_line(line(base(), rider(), obs=None), None)[1] == decision(
        "request_information", ("conditions",)
    )
    assert inspect_line(line(dict(base(), excerpt=None)), None)[1] == decision(
        "request_information", ("unit_price_minor",)
    )


def test_precedence():
    a, b = rider(), rider(document="r2", excerpt="Fee $75 per hour")
    for docs in ((a, b, base()), (base(), b, a)):
        assert inspect_line(line(*docs), None)[1] == decision("review")
    assert inspect_line(line(base(), a, dict(b, replaces="r1")), None)[0]["total_minor"] == 22500
    assert inspect_line(line(base(), dict(a, replaces="r2"), dict(b, replaces="r1")), None)[
        1
    ] == decision("review")
    for update in (dict(start=3), dict(stop=2), dict(line="other"), dict(signed=False)):
        assert inspect_line(line(base(), rider(**update)), None)[0]["total_minor"] == 15000
    with pytest.raises(ValueError):
        line(base(), base())


def test_quotes_and_arithmetic():
    p = line(base())
    claim = dict(
        decision("analyze", total=1, delta=2),
        unit_price_minor=5000,
        credit_minor=0,
        quantity=3,
        basis="per_unit",
        evidence=["Fee $50 per hour"],
    )
    assert inspect_line(p, claim)[1] == decision("analyze", total=15000, delta=1000)
    assert inspect_line(p, dict(claim, evidence=["$60 per hour"]))[1] == decision("review")
    assert inspect_line(line(base(), rider(unit="month")), claim)[1] == decision("review")
    assert inspect_line(line(dict(base(), excerpt="Fee $50 or $75")), claim)[1] == decision(
        "review"
    )
    assert "expected" not in request(p, "fake")["messages"][1]["content"]


def test_admission_and_failed_slots(monkeypatch):
    import json
    import sqlite3

    import httpx

    from revenue_obligations_run import execute, plan, readback
    from revenue_obligations_score import score

    monkeypatch.setattr("revenue_obligations_run.time.sleep", lambda _: None)
    db = sqlite3.connect(":memory:")
    captured = []

    def fake(req):
        payload = json.loads(req.content)
        assert payload["provider"]["allow_fallbacks"] is False
        assert not any(payload["provider"]["max_price"].values())
        assert set(json.loads(payload["messages"][1]["content"])) == {
            "line",
            "period",
            "unit",
            "quantity",
            "issued_minor",
            "observations",
            "documents",
        }
        captured.append(payload)
        return httpx.Response(503)

    with httpx.Client(transport=httpx.MockTransport(fake)) as client:
        execute(db, client, "fake")
        with pytest.raises(sqlite3.IntegrityError):
            execute(db, client, "fake")
    assert captured == plan()
    result = score(readback(db))
    assert result["attempts"] == 12 and result["scores"]["model"]["observed"] == 0
    assert result["scores"]["hybrid"]["exact_discrepancy_minor"] == 0


def test_prospective_reference_controls():
    from revenue_obligations_run import checked

    refs = checked("references")
    assert [refs[f"{f}{i}"]["expected_total_minor"] for f in "IJKL" for i in (1, 2)] == [
        22000 * 8,
        22000 * 8,
        50000 * 6,
        50000 * 6,
        665900,
        665900,
        800000,
        1000000,
    ]
    for c in checked("inputs"):
        packet = Packet.model_validate(c["packet"])
        key = c["id"]
        if key.endswith("3"):
            assert refs[key]["expected_total_minor"] is None
            continue
        base = refs[key]["expected_total_minor"]
        assert packet.issued_minor == base * (8 if key.endswith("1") else 11) // 10


def test_frozen_obligation_study():
    import json

    from revenue_benchmark import DATA, pin
    from revenue_obligations_run import checked
    from revenue_obligations_score import score

    records = json.loads((DATA / "revenue-obligations-observations-v5.json").read_bytes())
    assert pin(records) == "b0febc2161dc93007834f4ce7f1e6ef0c229ceba742b47130393f2921b0b00a3"
    report = score(records)
    assert report == json.loads((DATA / "revenue-obligations-results-v5.json").read_bytes())
    for arm, amount, controls in (
        ("rules", 512570, 4),
        ("model", 602570, 3),
        ("hybrid", 477370, 4),
    ):
        stats = report["scores"][arm]
        assert stats["discrepancy_minor"] == 602570
        assert stats["exact_discrepancy_minor"] == amount
        assert stats["correct_deferrals"] == controls
        assert not stats["wrong_financial_outputs"]
    assert report["scores"]["hybrid"]["unnecessary_reviews"] == ["I1", "J1", "J2"]
    incorrect_basis = []
    for c in checked("inputs"):
        key = c["id"]
        answer = records[key]["answer"]
        if answer["action"] == "analyze":
            expected = "flat" if c["packet"]["unit"] == "month" else "per_unit"
            if expected != answer["basis"]:
                incorrect_basis.append(key)
    assert incorrect_basis == ["I1", "J1"]
