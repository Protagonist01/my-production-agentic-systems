"""Exercise the real hosted adapter against disposable SQL, without an Azure account."""

import secrets
from datetime import UTC, datetime, timedelta

import psycopg
import pytest
from starlette.testclient import TestClient
from supply_chain.action_contracts import Shipment
from supply_chain.console_auth import provision, setup_console
from supply_chain.console_contracts import IncidentScope, Principal
from supply_chain.operations import enroll
from test_supply_operations import app as app

from supply_azure import EVENT, REGION, TENANT, build
from supply_cloud_store import PostgresJournal, setup_journal
from supply_pool import SupplyPool
from supply_profiling import Recorder
from supply_reliability import Audit


def test_host(app, request):
    server, trial, _, _ = app
    at = datetime.now(UTC) - timedelta(minutes=2)
    passwords = {r: secrets.token_urlsafe(22) for r in ("operator", "reviewer", "confirmer")}
    with server.connect(trial.name) as admin:
        admin.execute("CREATE ROLE supply_verifier NOLOGIN")
        setup_console(admin, trial.name)
        setup_journal(admin, trial.name, "supply_verifier")
        enroll(
            admin,
            EVENT,
            (
                Shipment(
                    tenant_id=TENANT,
                    shipment_id="shipment",
                    region=REGION,
                    observed_at=at,
                    expires_at=at + timedelta(hours=2),
                    estimated_delay_hours=12,
                ),
            ),
        )
        for role, password in passwords.items():
            provision(
                admin,
                Principal.model_validate(
                    dict(
                        tenant_id=TENANT,
                        actor_id=role,
                        role=role,
                        username=role,
                        scopes=(IncidentScope(event_id=EVENT, shipment_ids=("shipment",)),),
                    )
                ),
                password,
            )
    pool = SupplyPool(
        Recorder(),
        host="127.0.0.1",
        port=server.port,
        dbname=trial.name,
        user=trial.name,
        password=trial.password,
        connect_timeout=5,
    )
    request.addfinalizer(pool.close)
    host = "supply.test.canadacentral.azurecontainerapps.io"
    origin = "https://" + host
    web = build(pool, host, at)
    with TestClient(web, base_url=origin) as client:
        assert client.get("/health/live").status_code == 200
        assert client.get("/health/ready").status_code == 200
        assert client.get("/health/ready", headers={"host": "foreign.test"}).status_code == 403
        assert client.get("/api/session").status_code == 403
        login = {"username": "operator", "password": passwords["operator"]}
        denied = client.post("/api/login", json=login, headers={"origin": "https://wrong.test"})
        assert denied.status_code == 403
        client.headers["origin"] = origin
        response = client.post("/api/login", json=login)
        assert response.status_code == 200
        assert len(client.cookies.jar) == 2 and all(c.secure for c in client.cookies.jar)
        client.headers["x-csrf-token"] = next(
            c.value for c in client.cookies.jar if "csrf" in c.name
        )
        result = client.post("/api/assess", json={"event_id": EVENT})
        assert result.status_code == 200
        assert result.json()["shipments"][0]["state"] == "pending"
        assert result.json()["budget"]["spent_minor"] == "0"
        proposal = result.json()["shipments"][0]["snapshot"]["proposal"]
        assert proposal["command"]["action"] == "reroute"
        key = dict(
            event_id=EVENT, shipment_id="shipment", payload_sha256=proposal["payload_sha256"]
        )
        decision = dict(key, approve=True)
        assert client.post("/api/review", json=decision).status_code == 403

        def submit_as(role, endpoint, payload):
            with TestClient(web, base_url=origin) as other:
                other.headers["origin"] = origin
                credentials = {"username": role, "password": passwords[role]}
                assert other.post("/api/login", json=credentials).status_code == 200
                token = next(c.value for c in other.cookies.jar if "csrf" in c.name)
                other.headers["x-csrf-token"] = token
                response = other.post(endpoint, json=payload)
                assert response.status_code == 200
                return response.json()

        submit_as("reviewer", "/api/review", decision)
        for _ in range(2):
            assert client.post("/api/apply", json=key).status_code == 200
        final = submit_as("confirmer", "/api/confirm", dict(key, success=True))
        assert final["shipments"][0]["state"] == "confirmed"
        assert final["budget"]["spent_minor"] == "8000"
        assert any(n["state"] == "confirmed" for n in final["notices"])
        with TestClient(build(pool, host, at), base_url=origin) as restarted:
            restarted.headers["origin"] = origin
            assert restarted.post("/api/login", json=login).status_code == 200
            restored = restarted.get(f"/api/workbench/{EVENT}").json()
            assert restored["budget"]["spent_minor"] == "8000"
            assert restored["shipments"][0]["state"] == "confirmed"
        with pool.connect() as db:
            assert db.execute("SELECT count(*) FROM supply.ledger").fetchone()[0] == 1
    audit = Audit(TENANT, REGION, "dispatch", at - timedelta(hours=2), 60, 60, 60, 0)
    journal = PostgresJournal(pool.connect, audit)
    (check,) = journal.load().pending()
    assert not journal.reserve(EVENT, REGION)
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        journal.verify(check.report, "clear", received=datetime.now(UTC))
    with pool.connect() as db:
        assert not db.execute(
            "SELECT has_table_privilege(current_user,'supply.ledger','DELETE')"
        ).fetchone()[0]

    def verifier():
        db = server.connect(trial.name)
        db.execute("SET ROLE supply_verifier")
        return db

    assert PostgresJournal(verifier, audit).verify(
        check.report, "clear", received=datetime.now(UTC)
    )
    assert not journal.load().pending()
    pool.close()
    with TestClient(web, base_url=origin) as client:
        assert client.get("/health/ready").status_code == 503
        assert client.get("/health/live").status_code == 200
