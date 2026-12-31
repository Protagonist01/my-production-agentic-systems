"""Canada Central SIM rehearsal. No public model or administrator endpoints."""

import argparse
import asyncio
import json
import os
import re
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import psycopg
import uvicorn
from agent_harness.contracts import ModelRequest
from psycopg.conninfo import conninfo_to_dict
from starlette.responses import Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send
from supply_chain.action_contracts import Shipment
from supply_chain.console_auth import provision, setup_console
from supply_chain.console_contracts import Principal
from supply_chain.operations import enroll, setup

from supply_agent import SupplyAgent
from supply_cloud_store import PostgresJournal, setup_journal
from supply_pool import SupplyPool
from supply_profiled_runtime import application
from supply_profiling import Recorder
from supply_reliability import Audit
from supply_report_pilot import REPORTS
from supply_reports import Bulletin

LOCAL = "http://127.0.0.1:8877"
EVENT = "demo-incident"
TENANT = "demo"
REGION = "central"


def settings(dsn: str, user: str) -> dict[str, Any]:
    args = conninfo_to_dict(dsn)
    if (
        not re.fullmatch(r"[a-z0-9-]+\.postgres\.database\.azure\.com", str(args.get("host", "")))
        or args.get("dbname") != "supply_demo"
        or args.get("user") != user
        or args.get("sslmode") != "verify-full"
        or not args.get("password")
        or set(args) - {"host", "user", "dbname", "password", "sslmode", "port"}
    ):
        raise ValueError("dedicated Azure Supply DSN and verified TLS required")
    return dict(
        **args,
        sslrootcert="/etc/ssl/certs/ca-certificates.crt",
        connect_timeout=3,
        options="-c statement_timeout=5000 -c lock_timeout=2000",
    )


def migrate(admin: psycopg.Connection[Any], at: datetime, passwords: dict[str, str]) -> None:
    if len(set(passwords.values())) != 3:
        raise ValueError("three distinct demo passwords required")
    with admin.transaction():
        setup(admin, "supply_runtime")
        setup_console(admin, "supply_runtime")
        setup_journal(admin, "supply_runtime", "supply_verifier")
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
        for role in ("operator", "reviewer", "confirmer"):
            actor = Principal.model_validate_json(
                json.dumps(
                    dict(
                        username=role,
                        tenant_id=TENANT,
                        actor_id=role,
                        role=role,
                        scopes=[dict(event_id=EVENT, shipment_ids=["shipment"])],
                    )
                )
            )
            provision(admin, actor, passwords[role])


class HttpsConsole:
    """Exact external origin. Only the internal ASGI hop uses the loopback contract."""

    def __init__(self, inner: ASGIApp, pool: SupplyPool, hostname: str):
        if not re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+\.azurecontainerapps\.io", hostname):
            raise ValueError("expected exact Container Apps hostname")
        self.inner, self.pool, self.host = inner, pool, hostname.encode()

    def ready(self) -> bool:
        try:
            with self.pool.connect() as db:
                return bool(
                    db.execute(
                        """SELECT 1 FROM supply.budgets
                  WHERE tenant_id=%s AND event_id=%s
                  AND EXISTS (SELECT 1 FROM supply_app.accounts)
                  AND (SELECT count(*) FROM supply_feedback.log)>=0""",
                        (TENANT, EVENT),
                    ).fetchone()
                )
        except psycopg.Error:
            return False

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.inner(scope, receive, send)
            return
        headers = scope["headers"]
        hosts = [v for k, v in headers if k.lower() == b"host"]
        origins = [v for k, v in headers if k.lower() == b"origin"]
        if hosts != [self.host] or (
            (origins or scope["method"] != "GET") and origins != [b"https://" + self.host]
        ):
            await Response(status_code=403)(scope, receive, send)
            return
        if scope["path"] in ("/health/live", "/health/ready"):
            healthy = scope["path"] == "/health/live" or await asyncio.to_thread(self.ready)
            await Response(status_code=200 if healthy else 503)(scope, receive, send)
            return
        local: Scope = dict(scope)
        local["headers"] = [(k, v) for k, v in headers if k.lower() not in (b"host", b"origin")]
        local["headers"].append((b"host", b"127.0.0.1:8877"))
        if origins:
            local["headers"].append((b"origin", LOCAL.encode()))

        async def secure(msg: Message) -> None:
            if msg["type"] == "http.response.start":
                msg["headers"] = [
                    (k, v + b"; Secure" if k.lower() == b"set-cookie" else v)
                    for k, v in msg["headers"]
                ]
            await send(msg)

        await self.inner(local, receive, secure)


def build(pool: SupplyPool, hostname: str, at: datetime) -> HttpsConsole:
    # Fixed, explicitly simulated report. Never accept a report or audit from HTTP.
    audit = Audit(TENANT, REGION, "dispatch", at - timedelta(hours=2), 60, 60, 60, 0)
    journal = PostgresJournal(pool.connect, audit)
    fixture = json.loads((Path(__file__).parent / "docs/data/supply-reports-v1.json").read_bytes())[
        0
    ]
    bulletin = Bulletin(TENANT, REGION, at, at + timedelta(minutes=30), REPORTS[0], "dispatch")

    def generate(req: ModelRequest) -> str:
        if req.fingerprint() != fixture["request_sha256"]:
            raise ValueError("replay mismatch")
        return json.dumps(fixture["answer"])

    agent = SupplyAgent(
        journal, lambda tenant, region: bulletin, generate, lambda: True, pool.recorder
    )
    inner = application(
        pool.connect, pool.recorder, origin=LOCAL, trial_id="supply_demo", agent=agent
    )
    return HttpsConsole(inner, pool, hostname)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("operation", choices=("serve", "migrate"))
    args = parser.parse_args()
    at = datetime.fromisoformat(os.environ["SUPPLY_SCENARIO_AT"])
    if at.utcoffset() != timedelta(0):
        raise ValueError("UTC fixture timestamp required")
    if args.operation == "migrate":
        config = settings(os.environ["SUPPLY_MIGRATION_DSN"], "supply_migration")
        with psycopg.connect(**config) as admin:
            migrate(
                admin,
                at,
                {
                    r: os.environ["SUPPLY_" + r.upper() + "_PASSWORD"]
                    for r in ("operator", "reviewer", "confirmer")
                },
            )
        return
    pool = SupplyPool(
        Recorder(), **settings(os.environ["SUPPLY_DEMO_RUNTIME_DSN"], "supply_runtime")
    )
    try:
        uvicorn.run(
            build(pool, os.environ["SUPPLY_DEMO_HOSTNAME"], at),
            host="0.0.0.0",
            port=8080,
            proxy_headers=False,
            access_log=False,
            limit_concurrency=16,
        )
    finally:
        pool.close()


if __name__ == "__main__":
    main()
