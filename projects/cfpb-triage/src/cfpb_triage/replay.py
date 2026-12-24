"""Ephemeral authored demonstrations. No provider, queue or study writes."""

import secrets
from datetime import UTC, datetime
from threading import Lock
from typing import Any

from cfpb_triage.desk_auth import sha
from cfpb_triage.desk_contracts import Principal, StateChanged
from cfpb_triage.evaluation_store import WorkCommand, transition
from cfpb_triage.nemotron_smoke import NARRATIVE, TAXONOMY
from cfpb_triage.scope_routing import ScopeOutput
from cfpb_triage.source_contracts import ComplaintInput
from cfpb_triage.triage_contracts import ExtractedPrediction


def summary(row: dict[str, Any]) -> dict[str, Any]:
    result = row["result"] if row["arm"] == "assisted" else None
    reason = result["reason"] if result else None
    status = "ready"
    if row["accepted_at"]:
        status = "accepted"
    elif row["work_started"]:
        status = "in_progress"
    elif row["final_result"]:
        status = "correction_saved"
    elif reason == "operational_failure":
        status = "candidate_failed"
    elif not result and row["arm"] == "assisted":
        status = "waiting_for_candidate"
    keys = (
        "case_id",
        "version",
        "arm",
        "accepted_at",
        "measurement_basis",
        "created_at",
        "label",
        "source",
    )
    entry = {k: row[k] for k in keys if k in row}
    entry["status"] = status
    if row["arm"] == "assisted":
        entry["review_reason"] = reason
        if result:
            entry.update(
                reason=reason,
                scope=result.get("scope"),
                priority=(result.get("prediction") or {}).get("priority"),
            )
    return entry


def scenario(label: str, narrative: str, output: ScopeOutput | None) -> dict[str, Any]:
    case = secrets.token_hex(32)
    item = ComplaintInput(case_id=case, narrative=narrative)
    prediction = (
        output.classification.locate(item, TAXONOMY) if output and output.classification else None
    )
    result = dict(
        scope=output.scope if output else None,
        action="review_required" if prediction or not output else "scope_response",
        reason="risk_or_ambiguity"
        if prediction
        else "scope_response"
        if output
        else "operational_failure",
        prediction=prediction.model_dump(mode="json") if prediction else None,
        attempts=[
            dict(
                model="authored",
                route="cheap",
                output=output.model_dump(mode="json") if output else None,
                failure=None if output else "unavailable",
                usage=None,
            )
        ],
        timings=[],
    )
    return dict(
        case_id=case,
        label=label,
        version=1,
        arm="assisted",
        measurement_basis="invented",
        created_at=datetime.now(UTC).isoformat(),
        source="recorded_replay",
        source_note="Authored demonstration. No provider call. Temporary reviewer state.",
        complaint=item.model_dump(mode="json"),
        taxonomy=TAXONOMY.model_dump(mode="json"),
        result=result,
        final_result=None,
        accepted_at=None,
        active_seconds=0.0,
        work_started=None,
        work_kind=None,
    )


def scenarios() -> dict[str, dict[str, Any]]:
    quote = ("unauthorized transfer",)
    transfer = ExtractedPrediction(
        product="Checking account",
        issue="Unauthorized transfer",
        priority="elevated",
        ambiguity="clear",
        confidence=0.9,
        quotes=quote,
    )
    rows = [
        scenario(
            "Unauthorized transfer",
            NARRATIVE,
            ScopeOutput(scope="in_scope", confidence=0.9, classification=transfer, quotes=quote),
        ),
        scenario(
            "Unrelated request",
            "Could you suggest a recipe for lentil soup?",
            ScopeOutput(scope="out_of_scope", confidence=0.95, quotes=("recipe for lentil soup",)),
        ),
        scenario(
            "Priority correction",
            "My unauthorized transfer is still pending and someone has access.",
            ScopeOutput(
                scope="in_scope",
                confidence=0.8,
                classification=transfer.model_copy(update={"priority": "routine"}),
                quotes=quote,
            ),
        ),
        scenario("Provider unavailable", "I see an unauthorized transfer on my account.", None),
    ]
    return {r["case_id"]: r for r in rows}


class Replay:
    def __init__(self) -> None:
        self.lock = Lock()
        self.sessions: dict[
            str, tuple[dict[str, dict[str, Any]], dict[tuple[str, str], tuple[str, int]]]
        ] = {}

    def handle(
        self,
        user: Principal,
        token: str,
        case: str | None = None,
        command: WorkCommand | None = None,
        *,
        reset: bool = False,
    ) -> dict[str, Any]:
        if user.role != "reviewer" or not user.case_ids:
            raise PermissionError
        key = sha(token)
        with self.lock:
            if reset:
                if key not in self.sessions and len(self.sessions) >= 64:
                    self.sessions.pop(next(iter(self.sessions)))
                self.sessions[key] = (scenarios(), {})
            if key not in self.sessions:
                raise LookupError
            rows, receipts = self.sessions[key]
            if case is None:
                return {"cases": [summary(r) for r in rows.values()]}
            if case not in rows:
                raise LookupError
            row = rows[case]
            if command is None:
                started = row["work_started"]
                return {**row, "work_started": started.isoformat() if started else None}
            receipt = (case, command.command_id)
            fingerprint = sha(command.canonical_json())
            if receipt in receipts:
                old, version = receipts[receipt]
                if old != fingerprint:
                    raise StateChanged("command differs")
                return {"version": version}
            if (
                row["accepted_at"]
                or row["version"] != command.expected_version
                or len(receipts) >= 512
            ):
                raise StateChanged("restart or reload replay")
            now = datetime.now(UTC)
            version, started, kind, final = transition(row, command, now)
            row.update(
                version=version,
                work_started=started,
                work_kind=kind if started else None,
                active_seconds=row["active_seconds"] + command.active_seconds,
                final_result=final,
                accepted_at=now.isoformat() if command.operation == "accept" else None,
            )
            receipts[receipt] = (fingerprint, version)
            return {"version": version}
