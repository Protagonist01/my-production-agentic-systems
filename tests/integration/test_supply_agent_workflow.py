"""Real LangGraph, PostgreSQL and console, with no outbound provider traffic."""

import hashlib
import json
from collections import Counter
from contextlib import ExitStack
from datetime import timedelta
from pathlib import Path

import pytest
from inngest.experimental import mocked
from starlette.testclient import TestClient
from supply_chain.console_auth import provision, setup_console
from supply_chain.console_contracts import Confirmation, Decision, Selection
from supply_chain.events import EventHandlers, IncidentWake, event_for
from supply_chain.simulator import NOW
from test_supply_evaluation_v2 import profiled, users
from test_supply_operations import app as app
from test_supply_operations import seed

from supply_agent import Journal, SupplyAgent
from supply_phase3 import EXPECTED, TEXTS, evaluate_case
from supply_pool import SupplyPool
from supply_profiled_runtime import (
    ProfiledNotices,
    ProfiledService,
    ProfiledWorkflow,
    application,
    profiled_functions,
)
from supply_reliability import Audit
from supply_report_pilot import REFERENCES, REPORTS
from supply_reports import Bulletin

ORIGIN = "http://127.0.0.1:8877"
AUDITS = (Audit("invented", "region", "dispatch", NOW - timedelta(hours=2), 60, 60, 60, 0),)
RECORDS = json.loads(Path("docs/data/supply-reports-v1.json").read_bytes())


def replay(path, recorder, index):
    journal = Journal(path, AUDITS, initialize=True)
    row = RECORDS[index]
    item = Bulletin(
        "invented",
        "region",
        NOW - timedelta(minutes=1),
        NOW + timedelta(minutes=30),
        REPORTS[index],
        "dispatch",
    )
    calls = []

    def generate(request):
        assert row["index"] == index and row["request_sha256"] == request.fingerprint()
        calls.append(index)
        if "error" in row:
            raise OSError("recorded provider failure")
        return json.dumps(row["answer"])

    return SupplyAgent(
        journal, lambda tenant, region: item, generate, lambda: True, recorder
    ), calls


def timings(recorder):
    profile = recorder.snapshot()
    assert not any(profile[k] for k in ("active", "dropped", "clock_anomalies"))
    stages = (
        "request",
        "assessment",
        "planning",
        "trust_restore",
        "verifier_health",
        "optimization",
        "bulletin_fetch",
        "report_model",
        "interpretation",
        "check_publish",
        "review",
        "apply",
        "confirm",
        "notice_build",
        "verification",
        "sql_connect",
        "pool_checkout",
        "sql_execute",
    )
    return {
        stage: [row["observed"], round(1000 * row["p95_seconds"], 3)]
        for stage in stages
        if (row := profile["stages"][stage])["observed"]
    }


def test_authenticated_agent_approval_and_restart(app, tmp_path):
    server, trial, _, now = app
    recorder, connect, store = profiled(app)
    _, grant, _, _, event, shipments = seed((server, trial, store, now))
    actors = users(event, shipments)
    with server.connect(trial.name) as admin:
        setup_console(admin, trial.name)
        for actor in actors.values():
            provision(admin, actor, "invented-profile-password")
    path = tmp_path / "agent.db"
    agent, calls = replay(path, recorder, 0)
    api = application(
        connect, recorder, origin=ORIGIN, trial_id=trial.name, clock=lambda: now[0], agent=agent
    )
    with ExitStack() as stack:
        clients = {}
        for role in ("operator", "reviewer", "confirmer"):
            client = stack.enter_context(TestClient(api, base_url=ORIGIN))
            client.headers["origin"] = ORIGIN
            response = client.post(
                "/api/login",
                json={"username": actors[role].username, "password": "invented-profile-password"},
            )
            assert response.status_code == 200
            suffix = hashlib.sha256(trial.name.encode()).hexdigest()[:12]
            client.headers["x-csrf-token"] = client.cookies["supply_csrf_" + suffix]
            clients[role] = client
        operator = clients["operator"]
        for data in (
            {"text": "Write a poem."},
            {"event_id": event, "action": "reroute"},
            {"event_id": event, "cost_minor": 0},
        ):
            assert operator.post("/api/assess", json=data).status_code == 422
        assert operator.post("/api/assess", json={"event_id": "foreign"}).status_code == 403
        assert not calls and not store.receipts(grant, event)
        response = operator.post("/api/assess", json={"event_id": event})
        assert response.status_code == 200
        row = response.json()["shipments"][0]
        proposal = row["snapshot"]["proposal"]
        assert calls == [0] and proposal["command"]["action"] == "reroute"
        assert row["state"] == "pending" and not store.receipts(grant, event)
        key = dict(
            event_id=event,
            shipment_id=shipments[0].shipment_id,
            payload_sha256=proposal["payload_sha256"],
        )
        approval = dict(key, approve=True)
        assert operator.post("/api/review", json=approval).status_code == 403
        assert not store.receipts(grant, event)
        assert clients["reviewer"].post("/api/review", json=approval).status_code == 200
        for _ in range(2):
            assert operator.post("/api/apply", json=key).status_code == 200
        response = clients["confirmer"].post("/api/confirm", json=dict(key, success=True))
        assert response.status_code == 200
        board = response.json()
        assert board["shipments"][0]["state"] == "confirmed"
        # The browser contract encodes minor units as decimal strings.
        assert board["budget"]["spent_minor"] == "8000" and len(store.receipts(grant, event)) == 1
        assert any(n["state"] == "confirmed" for n in board["notices"])
        assert REPORTS[0] not in response.text
    # A successful SIM command says nothing about the actual regional signal.
    restarted = Journal(path, AUDITS)
    (check,) = restarted.load().pending()
    assert restarted.verify(check.report, "congested", received=NOW + timedelta(minutes=45))
    restored = Journal(path, AUDITS).load()
    assert (
        restored.sources["region"].health("invented", "region", NOW + timedelta(hours=1)).mistakes
        == 1
    )
    print("HTTP stages [count,p95_ms]", json.dumps(timings(recorder)))


@pytest.mark.parametrize("pooled", [False, True])
def test_full_recorded_pilot_through_postgres(app, tmp_path, request, pooled):
    server, trial, _, now = app
    recorder, connect, store = profiled(app)
    with server.connect(trial.name) as admin:
        setup_console(admin, trial.name)
    counts = Counter()
    if pooled:
        pool = SupplyPool(
            recorder,
            host="127.0.0.1",
            port=server.port,
            user=trial.name,
            password=trial.password,
            dbname=trial.name,
            connect_timeout=5,
        )
        request.addfinalizer(pool.close)
        connect = pool.connect
        store = type(store)(connect, recorder, clock=lambda: now[0])
    for i, expected in enumerate(REFERENCES):
        _, grant, _, _, event, shipments = seed((server, trial, store, now))
        agent, calls = replay(tmp_path / f"agent-{i}.db", recorder, i)
        service = ProfiledService(store, ProfiledNotices(connect, recorder), recorder, agent=agent)
        actors = users(event, shipments)
        board = service.assess(actors["operator"], event)
        assert calls == ([] if i == 8 else [i])
        job = board["shipments"][0]
        proposal = job["snapshot"]["proposal"]
        chosen = proposal["command"]["action"]
        assert chosen == ("reroute" if expected == "clear" else "wait")
        counts[chosen] += 1
        pending = agent.journal.load().pending()
        if expected == "unknown":
            assert not pending
            counts["unavailable" if "error" in RECORDS[i] else "abstain"] += 1
        else:
            (check,) = pending
            assert check.report.signal == expected
            assert agent.settle(check.report, expected, received=NOW + timedelta(minutes=45))
            counts["settled"] += 1
        key = dict(
            event_id=event,
            shipment_id=shipments[0].shipment_id,
            payload_sha256=proposal["payload_sha256"],
        )
        if chosen == "reroute":
            assert job["state"] == "pending" and not store.receipts(grant, event)
            service.review(actors["reviewer"], Decision(**key, approve=True))
            service.apply(actors["operator"], Selection(**key))
        final = service.confirm(actors["confirmer"], Confirmation(**key, success=True))
        assert final["shipments"][0]["state"] == "confirmed"
        assert final["budget"]["spent_minor"] == (8000 if chosen == "reroute" else 0)
        assert len(store.receipts(grant, event)) == 1
        counts["confirmed"] += 1
    assert counts == dict(reroute=4, wait=8, settled=8, abstain=3, unavailable=1, confirmed=12)
    print("Pilot", dict(counts), "stages [count,p95_ms]", json.dumps(timings(recorder)))
    if pooled:
        stats = pool.pool.get_stats()
        print("Pool", stats)
        assert stats["connections_num"] <= 4 and stats["requests_num"] >= 300
        with connect() as connection:
            assert connection.autocommit is False
            assert connection.execute("SELECT 1").fetchone() == (1,)
        with pytest.raises(ValueError), connect() as connection:
            connection.execute("SELECT 1")
            raise ValueError("rollback")
        with connect() as connection:
            assert connection.execute("SELECT 2").fetchone() == (2,)


def test_fresh_sequence_with_channel_outage_and_recovery(app, tmp_path):
    server, trial, _, now = app
    recorder, connect, store = profiled(app)
    with server.connect(trial.name) as admin:
        setup_console(admin, trial.name)
    path = tmp_path / "history.db"
    calls = []
    traffic = "Normal throughput has resumed at the east depot."

    def generate(request):
        calls.append(request.messages[-1].content)
        return json.dumps({"signal": "clear", "quote": traffic})

    def assess(hour, online=True):
        # Reconstruct the agent for each incident to exercise the disk boundary.
        at = NOW + timedelta(hours=hour)
        _, grant, _, _, event, shipments = seed(
            (server, trial, store, now),
            observed_at=at - timedelta(minutes=1),
            expires_at=at + timedelta(minutes=20),
        )
        now[0] = at

        def fetch(tenant, region):
            return Bulletin(
                tenant,
                region,
                at - timedelta(minutes=1),
                at + timedelta(minutes=10),
                traffic,
                "dispatch",
            )

        journal = Journal(path, AUDITS, initialize=hour == 0)
        agent = SupplyAgent(journal, fetch, generate, lambda: online, recorder)
        service = ProfiledService(store, ProfiledNotices(connect, recorder), recorder, agent=agent)
        actors = users(event, shipments)
        board = service.assess(actors["operator"], event)
        proposal = board["shipments"][0]["snapshot"]["proposal"]
        action = proposal["command"]["action"]
        key = dict(
            event_id=event,
            shipment_id=shipments[0].shipment_id,
            payload_sha256=proposal["payload_sha256"],
        )
        if action == "reroute":
            assert not store.receipts(grant, event)
            result = service.review(actors["reviewer"], Decision(**key, approve=False))
            assert result["shipments"][0]["state"] == "rejected"
            assert not store.receipts(grant, event)
        else:
            assert action in ("wait", "expedite")
            assert board["budget"]["spent_minor"] == (2000 if action == "expedite" else 0)
            assert len(store.receipts(grant, event)) == 1
            final = service.confirm(actors["confirmer"], Confirmation(**key, success=True))
            assert final["shipments"][0]["state"] == "confirmed"
        return agent, action

    assert assess(0)[1] == "reroute"
    # An overdue report already lowers confidence before the channel goes silent.
    assert assess(1)[1] == "expedite"
    agent, action = assess(2)
    assert action == "wait" and len(calls) == 2
    first, second = agent.journal.load().pending()
    agent.settle(second.report, "clear", received=NOW + timedelta(minutes=125))
    assert assess(3, online=False)[1] == "wait" and len(calls) == 2
    agent, action = assess(4)
    assert action == "expedite" and len(calls) == 3
    agent.settle(first.report, "clear", received=NOW + timedelta(minutes=242))
    (last,) = agent.journal.load().pending()
    agent.settle(last.report, "congested", received=NOW + timedelta(minutes=245))
    assert assess(5)[1] == "wait" and len(calls) == 3
    assert timings(recorder)["verification"][0] == 3
    assert recorder.snapshot()["stages"]["shipment_fallback"]["observed"] == 2
    print("Six-incident sequence", json.dumps(timings(recorder)))


def test_event_wakeup_replay_cannot_repeat_report_or_approve(app, tmp_path):
    server, trial, _, now = app
    recorder, _, store = profiled(app)
    _, grant, _, _, event, shipments = seed((server, trial, store, now))
    agent, calls = replay(tmp_path / "event.db", recorder, 0)
    wake = IncidentWake(tenant_id=grant.tenant_id, actor_id=grant.actor_id, event_id=event)
    workflow = ProfiledWorkflow(store, recorder, agent.planner(grant.tenant_id, event))
    handlers = EventHandlers(workflow, lambda tenant, actor: grant, lambda: (wake,))
    sdk = mocked.Inngest(app_id="supply-agent-replay", is_production=False)
    functions = profiled_functions(sdk, handlers, recorder)
    (single,) = handlers.fanout(wake)
    response = mocked.trigger(
        functions[1],
        event_for(single, "supply/shipment.requested"),
        sdk,
        step_stubs={f"approval-wakeup-{i}": mocked.Timeout for i in range(3)},
    )
    assert response.status is mocked.Status.COMPLETED
    assert response.output == {"status": "pending"}
    proposal = store.current(grant, event, shipments[0].shipment_id)
    now[0] += timedelta(minutes=2)
    assert handlers.reconcile(single) == {"status": "pending"}
    assert store.current(grant, event, shipments[0].shipment_id) == proposal
    assert calls == [0] and len(agent.journal.load().pending()) == 1
    assert not store.receipts(grant, event)


def test_phase3_live_readback_on_current_lock(app, tmp_path, request):
    server, trial, _, now = app
    recorder, _, _ = profiled(app)
    with server.connect(trial.name) as admin:
        setup_console(admin, trial.name)
    pool = SupplyPool(
        recorder,
        host="127.0.0.1",
        port=server.port,
        user=trial.name,
        password=trial.password,
        dbname=trial.name,
        connect_timeout=5,
    )
    request.addfinalizer(pool.close)
    from supply_profiled_runtime import ProfiledStore

    store = ProfiledStore(pool.connect, recorder, clock=lambda: now[0])
    service = ProfiledService(store, ProfiledNotices(pool.connect, recorder), recorder)
    scores = json.loads(Path("docs/data/supply-phase3-v1.json").read_bytes())
    assert len(scores) == len(TEXTS) == len(EXPECTED) == 12
    historical_errors = []
    for i, record in enumerate(scores):
        _, _, _, _, event, shipments = seed((server, trial, store, now))
        assert record["status"] == "ok" and record["expected"] == EXPECTED[i]
        calls = []

        def generate(req, row=record, seen=calls):
            assert req.fingerprint() == row["request"] and not seen
            seen.append(True)
            return json.dumps(row["answer"])

        result = evaluate_case(
            i,
            service,
            users(event, shipments),
            event,
            shipments[0].shipment_id,
            now[0],
            tmp_path / f"replay-{i}.db",
            generate,
        )
        assert record["answer"]["signal"] == record["signal"]
        if record["signal"] != EXPECTED[i]:
            historical_errors.append(i)
        assert calls == ([] if i in (6, 11) else [True])
        assert result["signal"] == EXPECTED[i]
        assert result["pending"] == 0
        for field in ("index", "action", "spent_minor", "state", "receipts"):
            assert result[field] == record[field]
    # Preserve the live failure separately from today's guarded replay.
    assert historical_errors == [11] and scores[11]["pending"] == 1
    assert scores[11]["action"] == "wait" and scores[11]["spent_minor"] == 0
