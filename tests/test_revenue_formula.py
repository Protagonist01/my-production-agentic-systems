import json
import sqlite3

import httpx
import pytest

from revenue_benchmark import evaluate
from revenue_formula import check, independent, propose
from revenue_formula_study import execute, load, plan, score
from revenue_obligations import Packet


def packet(k):
    return Packet.model_validate(next(c["packet"] for c in load("inputs") if c["id"] == k))


def test_original_references():
    for k, ref in load("references").items():
        p = packet(k)
        local, _ = check(p, None, outage="timeout")
        assert evaluate(ref, local)["correct"], k
        term = independent(p)
        if term:
            assert check(p, term.model_dump())[0] == local
    assert independent(packet("C2")) is None


def test_forged_formula():
    p = packet("A1")
    raw = independent(p).model_dump()
    assert check(p, raw)[0]["total_minor"] == 80000
    for change in (
        dict(rate_minor=1),
        dict(included_hours=0),
        dict(document="rider"),
        dict(kind="hourly"),
        dict(monthly_cap_minor=80000),
        dict(quote="$100.00 per hour"),
        dict(rate_minor=True),
        dict(total_minor=80000),
        dict(daily_cap_minor=1),
        dict(kind="review"),
    ):
        assert check(p, {**raw, **change})[0]["action"] == "review"
    assert check(p, None)[0]["action"] == "review"
    assert check(p, raw, outage="throttled")[0]["action"] == "review"
    assert check(packet("C2"), independent(packet("C1")).model_dump())[0]["action"] == "review"


def test_unverified_facts():
    p = packet("B2")
    term = independent(p).model_dump()
    for facts in (
        {},
        {"days_worked": 15, "hours_each_day": 5},
        {"days_worked": 1},
        {"days_worked": 0},
    ):
        assert check(p.model_copy(update={"observations": facts}), term)[0]["action"] == "review"
    d = packet("D1")
    assert (
        check(d.model_copy(update={"observations": {"tier": 1}}), independent(d).model_dump())[0][
            "action"
        ]
        == "review"
    )
    for k in ("A1", "B1", "C1", "D1"):
        p = packet(k)
        doc = p.documents[0]
        changed = doc.model_copy(update={"excerpt": doc.excerpt + " unless later adjusted"})
        assert independent(p.model_copy(update={"documents": [changed]})) is None


def test_wire_and_budget(monkeypatch):
    monkeypatch.setattr("revenue_formula_study.time.sleep", lambda _: None)
    calls = []

    def fake(req):
        payload = json.loads(req.content)
        calls.append(payload)
        assert payload["model"].endswith(":free")
        assert not payload["provider"]["allow_fallbacks"]
        assert not any(payload["provider"]["max_price"].values())
        assert "issued_minor" not in req.content.decode()
        assert "expected_" not in req.content.decode()
        answer = dict(
            kind="review",
            document="",
            quote="",
            rate_minor=None,
            included_hours=None,
            daily_cap_minor=None,
            monthly_cap_minor=None,
        )
        return httpx.Response(
            200,
            json=dict(
                model=payload["model"],
                provider="NVIDIA",
                usage={"cost": 0, "completion_tokens_details": {"reasoning_tokens": 0}},
                choices=[{"finish_reason": "stop", "message": {"content": json.dumps(answer)}}],
            ),
        )

    with (
        sqlite3.connect(":memory:") as db,
        httpx.Client(transport=httpx.MockTransport(fake)) as client,
    ):
        records = execute(db, client, "fake")
        assert execute(db, client, "fake") == records
        assert calls == plan() and len(calls) == 12
        report = score(records)
        assert report["verified_responses"] == 12
        assert not report["scores"]["hybrid"]["outputs"]
        assert report["scores"]["compiler"]["exact_discrepancy_minor"] == 350000
        assert not report["scores"]["compiler"]["wrong_outputs"]
        assert propose(packet("A1").model_copy(update={"issued_minor": 1})) == calls[0]


def test_stop_on_limit():
    with (
        sqlite3.connect(":memory:") as db,
        httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(429))) as client,
    ):
        records = execute(db, client, "fake")
        assert list(records) == ["A1"]
        with pytest.raises(ValueError):
            execute(db, client, "fake")
        assert db.execute("SELECT count(*) FROM revenue_formula_v9").fetchone()[0] == 1


def test_counterfactuals():
    for price in (85, 123, 909):
        for included in (1, 17, 40):
            for cap in (170, 998):
                for hours in (included, included + 1, included + 15):
                    p = packet("A1")
                    clause = (
                        f"Beyond {included} hours per month, Consultant may bill "
                        f"incremental fees at a rate of ${price} per hour not to exceed ${cap}"
                    )
                    doc = p.documents[0].model_copy(update={"excerpt": clause})
                    p = p.model_copy(update={"documents": [doc], "quantity": hours})
                    expected = 100 * min(cap, sum(price for _ in range(included, hours)))
                    assert check(p, None, outage="timeout")[0]["total_minor"] == expected
                    term = independent(p).model_dump()
                    assert check(p, term)[0]["total_minor"] == expected
                    assert (
                        check(p, dict(term, included_hours=included + 1))[0]["action"] == "review"
                    )
    for days in (1, 5, 12, 24):
        for hours in (1, 7, 8, 9, 16):
            p = packet("B1").model_copy(
                update={
                    "quantity": hours * days,
                    "observations": {"days_worked": days, "hours_each_day": hours},
                }
            )
            expected = 17500 * min(80, days * min(hours, 8))
            assert check(p, None, outage="unavailable")[0]["total_minor"] == expected
