"""Hosted Nemotron worker for the registered invented CFPB cases."""

import json
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import psycopg
from agent_harness.contracts import (
    Budget,
    CandidateVersions,
    ModelRequest,
    ModelResponse,
    RunContext,
)
from agent_harness.gateway import failed_response
from psycopg import sql
from psycopg.types.json import Jsonb

from cfpb_triage.desk_auth import ConnectionFactory
from cfpb_triage.desk_contracts import Principal
from cfpb_triage.evaluation_store import EvaluationStore
from cfpb_triage.evaluation_worker import unavailable
from cfpb_triage.nemotron_smoke import NARRATIVE, TAXONOMY, complete, nemotron_request
from cfpb_triage.scope_routing import NEMOTRON_MODEL, ScopeDecision, ScopePolicy, route_v2
from cfpb_triage.source_contracts import ComplaintInput
from cfpb_triage.triage_contracts import digest_text

CASES = (
    ComplaintInput(case_id=digest_text("cfpb-hosted-model-urgent-v1"), narrative=NARRATIVE),
    ComplaintInput(
        case_id=digest_text("cfpb-hosted-model-unrelated-v1"),
        narrative="Could you suggest a recipe for lentil soup?",
    ),
)
POLICY = ScopePolicy(
    taxonomy_sha256=TAXONOMY.digest(),
    reference_sha256=digest_text("cfpb-hosted-invented-v1"),
    mode="cheap_only",
    model_binding=NEMOTRON_MODEL,
)


def setup(admin: ConnectionFactory, reviewer: Principal, runtime_role: str) -> None:
    """Retain historical cases and add a distinct authorization for the model exercise."""
    expanded = reviewer.model_copy(
        update={"case_ids": reviewer.case_ids + tuple(c.case_id for c in CASES)}
    )
    with admin() as db:
        db.execute("SELECT pg_advisory_xact_lock(73414040)")
        db.execute(
            sql.SQL(
                "CREATE TABLE IF NOT EXISTS cfpb_eval.nemotron_attempts ("
                "tenant_id text NOT NULL CHECK (tenant_id = {}), "
                "case_id text PRIMARY KEY CHECK (case_id IN ({}, {})), "
                "lease text NOT NULL, request_sha256 text NOT NULL, "
                "reserved_at timestamptz NOT NULL DEFAULT now(), "
                "FOREIGN KEY (tenant_id,case_id) REFERENCES cfpb_eval.cases)"
            ).format(
                sql.Literal(reviewer.tenant_id),
                sql.Literal(CASES[0].case_id),
                sql.Literal(CASES[1].case_id),
            )
        )
        db.execute(
            sql.SQL("GRANT SELECT, INSERT ON cfpb_eval.nemotron_attempts TO {}").format(
                sql.Identifier(runtime_role)
            )
        )
        row = db.execute(
            "SELECT principal FROM cfpb_app.accounts WHERE username=%s FOR UPDATE",
            (reviewer.username,),
        ).fetchone()
        if row is None or Principal.model_validate_json(json.dumps(row[0])) not in (
            reviewer,
            expanded,
        ):
            raise ValueError("unexpected CFPB reviewer principal")
        db.execute(
            "UPDATE cfpb_app.accounts SET principal=%s WHERE username=%s",
            (Jsonb(expanded.model_dump(mode="json")), reviewer.username),
        )


def seed(store: EvaluationStore, reviewer: Principal) -> None:
    for complaint in CASES:
        try:
            store.enroll_evaluation(
                reviewer.tenant_id,
                complaint,
                TAXONOMY,
                POLICY,
                family=complaint.case_id,
                actor=reviewer.actor_id,
                arm="assisted",
                review_ref="constructed-cfpb-nemotron-v1",
            )
        except psycopg.errors.UniqueViolation:
            with store.connect() as db:
                row = db.execute(
                    "SELECT complaint,taxonomy,policy,actor_id,arm,family,"
                    "review_ref,measurement_basis "
                    "FROM cfpb_eval.cases WHERE tenant_id=%s AND case_id=%s",
                    (reviewer.tenant_id, complaint.case_id),
                ).fetchone()
                if row != (
                    complaint.model_dump(mode="json"),
                    TAXONOMY.model_dump(mode="json"),
                    POLICY.model_dump(mode="json"),
                    reviewer.actor_id,
                    "assisted",
                    complaint.case_id,
                    "constructed-cfpb-nemotron-v1",
                    "invented",
                ):
                    raise


@dataclass(frozen=True)
class HostedGateway:
    connect: ConnectionFactory
    key: str = field(repr=False)
    lease: str
    version: int

    def generate(self, context: RunContext, request: ModelRequest) -> ModelResponse:
        fixture = next((c for c in CASES if c.case_id == context.case_id), None)
        if fixture is None or request != nemotron_request(fixture.narrative):
            return failed_response(
                request, "permission_denied", "Unapproved hosted request", dispatched=False
            )
        try:
            with self.connect() as db:
                reserved = db.execute(
                    "INSERT INTO cfpb_eval.nemotron_attempts"
                    "(tenant_id,case_id,lease,request_sha256) "
                    "SELECT j.tenant_id,j.case_id,j.lease,%s FROM cfpb_eval.jobs j "
                    "JOIN cfpb_eval.cases c USING(tenant_id,case_id) "
                    "WHERE j.tenant_id=%s AND j.case_id=%s AND j.lease=%s AND j.state='leased' "
                    "AND j.lease_until>now() AND j.attempts=1 AND c.accepted_at IS NULL "
                    "AND c.final_result IS NULL AND c.version=%s AND c.policy->>'model_binding'=%s "
                    "FOR UPDATE OF c "
                    "ON CONFLICT (case_id) DO NOTHING RETURNING case_id",
                    (
                        request.fingerprint(),
                        context.tenant_id,
                        context.case_id,
                        self.lease,
                        self.version,
                        NEMOTRON_MODEL,
                    ),
                ).fetchone()
        except psycopg.Error:
            return failed_response(
                request, "unavailable", "Hosted reservation failed", dispatched=False
            )
        if reserved is None:
            return failed_response(
                request, "budget_exhausted", "Hosted attempt unavailable", dispatched=False
            )
        return complete(self.key, request)


def assess(claim: dict[str, Any], connect: ConnectionFactory, key: str) -> ScopeDecision:
    complaint = ComplaintInput.model_validate_json(json.dumps(claim["complaint"]))
    if (
        complaint not in CASES
        or claim["measurement_basis"] != "invented"
        or claim["review_ref"] != "constructed-cfpb-nemotron-v1"
        or claim["case_id"] != complaint.case_id
        or claim["taxonomy"] != TAXONOMY.model_dump(mode="json")
        or claim["policy"] != POLICY.model_dump(mode="json")
    ):
        return unavailable(claim)
    now = datetime.now(UTC)
    return route_v2(
        HostedGateway(connect, key, claim["lease"], claim["version"]),
        RunContext(
            run_id=claim["lease"],
            tenant_id=claim["tenant_id"],
            agent_id="cfpb-triage",
            case_id=complaint.case_id,
            trial_id="cfpb-hosted-nemotron-v1",
            business_event_id=complaint.case_id,
            mode="fresh_candidate",
            clock=now,
            deadline=now + timedelta(seconds=25),
            seed=0,
            budget=Budget(
                max_model_calls=1, max_tokens=4096, max_cost=Decimal(0), cost_currency="USD"
            ),
            versions=CandidateVersions(
                code_revision="cfpb-hosted-nemotron-v1",
                candidate=NEMOTRON_MODEL,
                data_snapshot=digest_text(complaint.narrative),
                policy=digest_text(POLICY.canonical_json()),
                environment_lock="cfpb-azure-evaluation",
            ),
        ),
        complaint,
        TAXONOMY,
        POLICY,
        prepare_request=lambda request: nemotron_request(complaint.narrative),
    )


def status(connect: ConnectionFactory, reviewer: Principal) -> dict[str, Any]:
    with connect() as db:
        rows = db.execute(
            "SELECT c.case_id, a.case_id IS NOT NULL, c.result, c.accepted_at IS NOT NULL, "
            "c.final_result IS NOT NULL, c.final_result='null'::jsonb "
            "FROM cfpb_eval.cases c LEFT JOIN cfpb_eval.nemotron_attempts a "
            "USING (tenant_id,case_id) WHERE c.tenant_id=%s AND c.case_id=ANY(%s)",
            (reviewer.tenant_id, [case.case_id for case in CASES]),
        ).fetchall()
    cases = []
    for case_id, reserved, result, accepted, judged, stranded in rows:
        case: dict[str, Any] = {"case_id": case_id, "reserved": reserved, "accepted": accepted}
        case.update(
            published=result is not None,
            corrected=bool(judged and not accepted and not stranded),
            json_null=bool(stranded),
        )
        if result is not None:
            decision = ScopeDecision.model_validate_json(json.dumps(result))
            attempt = decision.attempts[-1]
            case.update(
                model=attempt.model,
                scope=decision.scope,
                action=decision.action,
                failure=attempt.failure,
                usage=attempt.usage.model_dump(mode="json") if attempt.usage else None,
            )
        cases.append(case)
    return {
        "reserved_attempts": sum(case["reserved"] for case in cases),
        "enrolled": len(cases),
        "published": sum(case["published"] for case in cases),
        "reserved_unpublished": sum(case["reserved"] and not case["published"] for case in cases),
        "published_failures": sum(case.get("failure") is not None for case in cases),
        "invalid_responses": sum(case.get("failure") == "invalid_response" for case in cases),
        "cases": cases,
    }
