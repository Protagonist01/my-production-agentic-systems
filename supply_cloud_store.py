"""Postgres journal for the hosted, single-tenant SIM. Separate migration authority."""

import hashlib
import json
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict
from datetime import datetime
from typing import Any

from psycopg import Connection, sql
from supply_chain.operations import ConnectionFactory

from supply_adaptive import Observation, Signal
from supply_agent import History, Journal
from supply_reliability import Audit
from supply_trust import Check


def setup_journal(admin: Connection[Any], runtime: str, verifier: str) -> None:
    if runtime == verifier:
        raise ValueError("separate verification authority required")
    with admin.transaction():
        admin.execute("CREATE SCHEMA IF NOT EXISTS supply_feedback")
        admin.execute("REVOKE ALL ON SCHEMA supply_feedback FROM PUBLIC")
        admin.execute("""CREATE TABLE IF NOT EXISTS supply_feedback.attempts(
          generation text, incident text, region text, PRIMARY KEY(generation,incident,region))""")
        admin.execute("""CREATE TABLE IF NOT EXISTS supply_feedback.log(
          seq bigint GENERATED ALWAYS AS IDENTITY, generation text NOT NULL, region text NOT NULL,
          observed text NOT NULL, expires text, signal text, probe boolean, requested text,
          actual text, received text, PRIMARY KEY(generation,seq),
          CHECK ((actual IS NULL AND received IS NULL
                  AND signal IS NOT NULL AND requested IS NOT NULL)
          OR (actual IS NOT NULL AND received IS NOT NULL
              AND signal IS NULL AND requested IS NULL)))""")
        for role in (runtime, verifier):
            for stmt in (
                "GRANT USAGE ON SCHEMA supply_feedback TO {}",
                "GRANT SELECT ON supply_feedback.log TO {}",
            ):
                admin.execute(sql.SQL(stmt).format(sql.Identifier(role)))
        admin.execute(
            sql.SQL("GRANT SELECT,INSERT ON supply_feedback.attempts TO {}").format(
                sql.Identifier(runtime)
            )
        )
        admin.execute(
            sql.SQL("""GRANT INSERT(generation,region,observed,expires,signal,probe,requested)
          ON supply_feedback.log TO {}""").format(sql.Identifier(runtime))
        )
        admin.execute(
            sql.SQL("""GRANT INSERT(generation,region,observed,actual,received)
          ON supply_feedback.log TO {}""").format(sql.Identifier(verifier))
        )


class PostgresJournal(Journal):
    def __init__(self, connect: ConnectionFactory, audit: Audit):
        self.connect = connect
        self.audits = (audit,)
        self.tenant = audit.tenant
        self.binding = hashlib.sha256(
            json.dumps(asdict(audit), sort_keys=True, default=str).encode()
        ).hexdigest()

    @contextmanager
    def _session(self, *, write: bool = False) -> Iterator[Connection[Any]]:
        with self.connect() as db, db.transaction():
            db.execute("SET LOCAL lock_timeout='2s'")
            if write:
                db.execute("SELECT pg_advisory_xact_lock(73412055)")
            yield db

    def _read(self, db: Connection[Any]) -> History:
        return self.replay(
            db.execute(
                """SELECT region,observed,expires,signal,probe,requested,
                actual,received FROM supply_feedback.log WHERE generation=%s ORDER BY seq""",
                (self.binding,),
            ).fetchall()
        )

    def load(self) -> History:
        with self._session() as db:
            return self._read(db)

    def reserve(self, incident: str, region: str) -> bool:
        with self._session(write=True) as db:
            existing = db.execute(
                """SELECT region FROM supply_feedback.attempts
              WHERE generation=%s AND incident=%s""",
                (self.binding, incident),
            ).fetchall()
            if len(existing) >= 2 or (region,) in existing:
                return False
            db.execute(
                "INSERT INTO supply_feedback.attempts VALUES(%s,%s,%s)",
                (self.binding, incident, region),
            )
            return True

    def publish(self, revision: int, checks: tuple[Check, ...]) -> bool:
        with self._session(write=True) as db:
            if self._read(db).revision != revision:
                return False
            for check in checks:
                r = check.report
                db.execute(
                    """INSERT INTO supply_feedback.log
                (generation,region,observed,expires,signal,probe,requested)
                VALUES(%s,%s,%s,%s,%s,%s,%s)""",
                    (
                        self.binding,
                        r.region,
                        r.observed_at.isoformat(),
                        r.expires_at.isoformat(),
                        r.signal,
                        check.probe,
                        check.requested.isoformat(),
                    ),
                )
            return True

    def verify(self, report: Observation, actual: Signal, *, received: datetime) -> bool:
        with self._session(write=True) as db:
            state = self._read(db)
            if report.tenant != self.tenant or report.region not in state.sources:
                raise PermissionError("unexpected verifier scope")
            if not state.sources[report.region].verify(report, actual, received=received):
                return False
            db.execute(
                """INSERT INTO supply_feedback.log
            (generation,region,observed,actual,received) VALUES(%s,%s,%s,%s,%s)""",
                (
                    self.binding,
                    report.region,
                    report.observed_at.isoformat(),
                    actual,
                    received.isoformat(),
                ),
            )
            return True
