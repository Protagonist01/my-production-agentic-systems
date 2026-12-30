"""Opt-in Supply demo. PostgreSQL owns actions. A local journal owns report feedback."""

import json
import sqlite3
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from agent_harness.contracts import ModelRequest
from supply_chain.action_contracts import Action, Shipment
from supply_chain.workflow import Planner

from supply_adaptive import Observation, Signal, plan
from supply_profiling import Recorder
from supply_reliability import Audit
from supply_reports import Bulletin, report_reader
from supply_trust import HOUR, Check, FeedbackPlanner, SourceTrust


@dataclass
class History:
    sources: dict[str, SourceTrust]
    revision: int = 0
    last_reply: datetime | None = None
    last_activity: datetime | None = None

    def pending(self) -> tuple[Check, ...]:
        return tuple(check for source in self.sources.values() for check in source.pending())

    def silent(self, now: datetime) -> bool:
        # Conservative demo threshold. Late replies reopen the channel, not the source.
        return (
            sum(
                now - c.requested >= HOUR
                and (self.last_reply is None or c.requested >= self.last_reply)
                for c in self.pending()
            )
            >= 2
        )


class Journal:
    """One private file per tenant and audit generation. Never silently reseed on reopen."""

    def __init__(self, path: Path, audits: tuple[Audit, ...], *, initialize: bool = False):
        if (
            not audits
            or len({a.tenant for a in audits}) != 1
            or len({a.region for a in audits}) != len(audits)
        ):
            raise ValueError("one tenant and distinct regions required")
        self.path = path.resolve()
        self.tenant = audits[0].tenant
        self.audits = tuple(sorted(audits, key=lambda a: a.region))
        self.binding = json.dumps([asdict(a) for a in self.audits], default=str, sort_keys=True)
        if initialize:
            db = sqlite3.connect(self.path, autocommit=True)
            try:
                db.execute("BEGIN IMMEDIATE")
                db.execute("CREATE TABLE binding (audit TEXT NOT NULL)")
                db.execute("INSERT INTO binding VALUES (?)", (self.binding,))
                db.execute("""CREATE TABLE log (region TEXT, observed TEXT, expires TEXT,
                               signal TEXT, probe INTEGER, requested TEXT,
                               actual TEXT, received TEXT)""")
                db.execute("""CREATE TABLE attempts (incident TEXT, region TEXT,
                               PRIMARY KEY(incident,region))""")
                db.execute("COMMIT")
            finally:
                db.close()
        self.load()

    @contextmanager
    def _open(self, *, write: bool = False) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self.path.as_uri() + "?mode=rw", uri=True, timeout=2)
        try:
            with db:
                db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                if db.execute("SELECT audit FROM binding").fetchall() != [(self.binding,)]:
                    raise ValueError("wrong tenant or audit generation")
                yield db
        finally:
            db.close()

    def reserve(self, incident: str, region: str) -> bool:
        # A crash consumes its slot. Never hold the journal lock during inference.
        with self._open(write=True) as db:
            rows = db.execute(
                "SELECT region FROM attempts WHERE incident=?", (incident,)
            ).fetchall()
            if len(rows) >= 2 or (region,) in rows:
                return False
            db.execute("INSERT INTO attempts VALUES (?,?)", (incident, region))
            return True

    def _restore(self, db: sqlite3.Connection) -> History:
        return self.replay(db.execute("SELECT * FROM log ORDER BY rowid"))

    def replay(self, rows: Iterable[tuple[Any, ...]]) -> History:
        state = History({a.region: SourceTrust(a, penalize_errors=True) for a in self.audits})
        for region, observed, expires, signal, probe, requested, actual, received in rows:
            tracker = state.sources[region]
            at = datetime.fromisoformat(observed)
            if received is None:
                report = Observation(
                    self.tenant,
                    region,
                    at,
                    datetime.fromisoformat(expires),
                    signal,
                    tracker.audit.source,
                )
                state.last_activity = datetime.fromisoformat(requested)
                tracker.record(report, state.last_activity, probe=bool(probe))
            else:
                state.last_activity = state.last_reply = datetime.fromisoformat(received)
                tracker.verify(tracker.requests[at].report, actual, received=state.last_reply)
            state.revision += 1
        return state

    def load(self) -> History:
        with self._open() as db:
            return self._restore(db)

    def publish(self, revision: int, checks: tuple[Check, ...]) -> bool:
        with self._open(write=True) as db:
            if db.execute("SELECT count(*) FROM log").fetchone()[0] != revision:
                return False
            for check in checks:
                r = check.report
                db.execute(
                    "INSERT INTO log VALUES (?,?,?,?,?,?,NULL,NULL)",
                    (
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
        """Trusted verifier only. The outcome must match a pending report exactly."""
        with self._open(write=True) as db:
            state = self._restore(db)
            if report.tenant != self.tenant or report.region not in state.sources:
                raise PermissionError("unexpected verifier scope")
            if state.last_activity and received < state.last_activity:
                raise ValueError("nonmonotone receipt")
            if not state.sources[report.region].verify(report, actual, received=received):
                return False
            db.execute(
                "INSERT INTO log VALUES (?,?,NULL,NULL,NULL,NULL,?,?)",
                (report.region, report.observed_at.isoformat(), actual, received.isoformat()),
            )
            return True


@dataclass(frozen=True)
class SupplyAgent:
    journal: Journal
    fetch: Callable[[str, str], Bulletin | None]
    generate: Callable[[ModelRequest], str]
    verifier_available: Callable[[], bool]
    recorder: Recorder

    def settle(self, report: Observation, actual: Signal, *, received: datetime) -> bool:
        with self.recorder.phase("verification"):
            return self.journal.verify(report, actual, received=received)

    def planner(self, tenant: str, incident: str) -> Planner:
        if tenant != self.journal.tenant:
            raise PermissionError("agent tenant mismatch")

        def choose(
            shipments: tuple[Shipment, ...], budget_minor: int, *, now: datetime
        ) -> dict[str, Action]:
            if any(s.tenant_id != tenant for s in shipments):
                raise PermissionError("shipment tenant mismatch")
            if not shipments:
                return {}

            def fallback() -> dict[str, Action]:
                with self.recorder.phase("shipment_fallback"):
                    return plan(shipments, budget_minor, now=now).actions

            try:
                with self.recorder.phase("verifier_health"):
                    available = self.verifier_available()
                if available is not True:
                    return fallback()
                state = self.recorder.call("trust_restore", self.journal.load)
                if (state.last_activity and state.last_activity >= now) or state.silent(now):
                    return fallback()

                def fetch(account: str, region: str) -> Bulletin | None:
                    with self.recorder.phase("bulletin_fetch"):
                        if not self.journal.reserve(incident, region):
                            return None
                        item = self.fetch(account, region)
                        source = state.sources[region]
                        if (
                            not isinstance(item, Bulletin)
                            or item.source != source.audit.source
                            or item.observed_at in source.requests
                            or item.observed_at
                            <= (source.audit.last_report or source.audit.through)
                        ):
                            return None
                        return item

                def generate(req: ModelRequest) -> str:
                    return self.recorder.call("report_model", self.generate, req)

                reader = report_reader(now, fetch, generate)

                def read(account: str, region: str) -> Observation | None:
                    with self.recorder.phase("interpretation"):
                        return reader(account, region)

                planner = FeedbackPlanner(state.sources, read)
                with self.recorder.phase("optimization"):
                    choice = planner.assess(shipments, budget_minor, now=now, max_probes=1)
                if not self.recorder.call(
                    "check_publish", self.journal.publish, state.revision, planner.checks
                ):
                    return fallback()
                return choice.actions
            except (sqlite3.Error, ValueError, TypeError, KeyError, OSError, RuntimeError):
                return fallback()

        return choose
