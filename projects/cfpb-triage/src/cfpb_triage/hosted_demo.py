"""Protected Azure exercise desk with one-time invented bootstrap and a review-only worker."""

import argparse
import json
import os
import re
from typing import Any, cast

import psycopg
import uvicorn
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from psycopg.conninfo import conninfo_to_dict

from cfpb_triage import hosted_nemotron
from cfpb_triage.desk_api import create_app
from cfpb_triage.desk_auth import AuthStore, ConnectionFactory, provision, setup_review
from cfpb_triage.desk_contracts import Principal
from cfpb_triage.desk_store import DeskStore
from cfpb_triage.evaluation_store import EvaluationStore, provision_participant, setup_evaluation
from cfpb_triage.evaluation_worker import step_evaluation
from cfpb_triage.nemotron_smoke import COMPLAINT, POLICY, TAXONOMY
from cfpb_triage.scope_routing import NEMOTRON_MODEL

DATABASE = "cfpb_demo"
RUNTIME_ROLE = "cfpb_demo_runtime"
SCHEMAS = ("cfpb_app", "cfpb_eval")
REVIEWER = Principal(
    username="cfpb-demo-reviewer",
    tenant_id="cfpb-demo",
    actor_id="cfpb-demo-reviewer",
    role="reviewer",
    case_ids=(COMPLAINT.case_id,),
)


def connection_factory(dsn: str, *, migration: bool = False) -> ConnectionFactory:
    options = conninfo_to_dict(dsn)
    host = options.get("host")
    user = options.get("user")
    if (
        not isinstance(host, str)
        or not re.fullmatch(r"[a-z0-9-]+\.postgres\.database\.azure\.com", host)
        or options.get("dbname") != DATABASE
        or options.get("sslmode") != "verify-full"
        or "hostaddr" in options
        or not options.get("password")
        or not user
        or (user == RUNTIME_ROLE if migration else user != RUNTIME_ROLE)
    ):
        raise ValueError("dedicated CFPB Azure database, role and verified TLS required")

    def connect() -> psycopg.Connection[tuple[Any, ...]]:
        return psycopg.connect(
            dsn,
            connect_timeout=2,
            options="-c statement_timeout=5000 -c lock_timeout=1000",
            application_name="cfpb-evaluation-demo",
        )

    return connect


def bootstrap(connect: ConnectionFactory, password: str) -> None:
    if not 32 <= len(password) <= 128:
        raise ValueError("strong demo reviewer password required")

    with connect() as admin:
        admin.execute("SELECT pg_advisory_xact_lock(73414038)")
        if admin.execute(
            "SELECT 1 FROM pg_namespace WHERE nspname = ANY(%s)", (list(SCHEMAS),)
        ).fetchone():
            raise ValueError("CFPB demo schemas already exist")
        if not admin.execute(
            "SELECT 1 FROM pg_roles WHERE rolname=%s AND rolcanlogin AND NOT rolsuper "
            "AND NOT rolcreatedb AND NOT rolcreaterole AND NOT rolreplication "
            "AND NOT rolbypassrls AND rolconnlimit BETWEEN 1 AND 4",
            (RUNTIME_ROLE,),
        ).fetchone():
            raise ValueError("CFPB runtime role is unavailable or overprivileged")
        setup_review(admin, RUNTIME_ROLE)
        setup_evaluation(admin, RUNTIME_ROLE)
        provision(admin, REVIEWER, password)
        provision_participant(admin, REVIEWER.tenant_id, REVIEWER.actor_id)


def seed(connect: ConnectionFactory) -> None:
    EvaluationStore(connect).enroll_evaluation(
        REVIEWER.tenant_id,
        COMPLAINT,
        TAXONOMY,
        POLICY,
        family="cfpb-invented-unauthorized-transfer",
        actor=REVIEWER.actor_id,
        arm="assisted",
        review_ref="constructed-cfpb-evaluation-exercise",
    )


def verify_runtime(connect: ConnectionFactory) -> None:
    with connect() as db:
        if (
            db.execute(
                "SELECT 1 FROM pg_roles WHERE pg_has_role(current_user, oid, 'MEMBER') "
                "AND (rolsuper OR rolcreaterole OR rolcreatedb OR rolbypassrls OR rolreplication "
                "OR rolname IN ('azure_pg_admin', 'pg_read_all_data', 'pg_write_all_data')) LIMIT 1"
            ).fetchone()
            or db.execute(
                "SELECT 1 FROM pg_namespace WHERE nspname = ANY(%s) "
                "AND pg_has_role(current_user, nspowner, 'MEMBER') LIMIT 1",
                (list(SCHEMAS),),
            ).fetchone()
        ):
            raise ValueError("CFPB runtime must not have database administration privileges")
        if not db.execute(
            "SELECT 1 FROM pg_roles WHERE rolname=current_user AND rolconnlimit BETWEEN 1 AND 4"
        ).fetchone():
            raise ValueError("CFPB runtime database connection budget required")


def queue_status(connect: ConnectionFactory) -> dict[str, int | None]:
    with connect() as db:
        row = db.execute(
            "SELECT count(*) FILTER (WHERE accepted_at IS NULL), "
            "extract(epoch FROM (now() - min(created_at) FILTER (WHERE accepted_at IS NULL))), "
            "(SELECT count(*) FROM cfpb_eval.jobs WHERE state IN ('pending', 'leased')), "
            "count(*), count(accepted_at), "
            "count(*) FILTER (WHERE accepted_at IS NULL AND jsonb_typeof(final_result)='object'), "
            "count(*) FILTER (WHERE final_result='null'::jsonb), "
            "count(result), count(*) FILTER (WHERE result->>'reason'='operational_failure'), "
            "(SELECT count(*) FROM cfpb_eval.jobs j JOIN cfpb_eval.cases c "
            "USING(tenant_id,case_id) "
            "WHERE c.accepted_at IS NULL AND c.final_result IS NULL AND "
            "(j.state='pending' OR (j.state='leased' AND j.lease_until<=now()))), "
            "(SELECT count(*) FROM cfpb_eval.jobs WHERE state='leased' AND lease_until<=now()) "
            "FROM cfpb_eval.cases"
        ).fetchone()
    if row is None:
        raise ValueError("CFPB queue counters unavailable")
    (
        waiting,
        age,
        jobs,
        enrolled,
        accepted,
        corrected,
        stranded,
        published,
        failed,
        eligible,
        expired,
    ) = cast(tuple[Any, ...], row)
    return {
        "pending_review": waiting,
        "oldest_pending_seconds": max(0, int(age)) if age is not None else None,
        "unfinished_jobs": jobs,
        "enrolled": enrolled,
        "accepted": accepted,
        "corrected_unaccepted": corrected,
        "json_null_judgments": stranded,
        "published": published,
        "published_failures": failed,
        "claimable_jobs": eligible,
        "expired_leases": expired,
    }


def application(connect: ConnectionFactory, hostname: str) -> FastAPI:
    if not re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+\.azurecontainerapps\.io", hostname):
        raise ValueError("explicit Azure Container Apps hostname required")
    app = create_app(
        DeskStore(connect),
        AuthStore(connect),
        origin=f"https://{hostname}",
        trial_id=hostname,
        evaluation=EvaluationStore(connect),
        hosted_demo=True,
    )

    @app.get("/health/live")
    def live() -> dict[str, bool]:
        return {"ok": True}

    @app.get("/health/ready")
    def ready() -> JSONResponse:
        try:
            with connect() as db:
                db.execute("SET LOCAL statement_timeout=500")
                db.execute("SELECT 1 FROM cfpb_app.accounts LIMIT 1")
                db.execute("SELECT 1 FROM cfpb_eval.jobs LIMIT 1")
        except psycopg.Error:
            return JSONResponse({"ok": False}, status_code=503)
        return JSONResponse({"ok": True})

    return app


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "mode",
        choices=(
            "bootstrap",
            "seed",
            "serve",
            "worker",
            "status",
            "enable-model",
            "seed-model",
            "model-worker",
            "model-status",
        ),
    )
    args = parser.parse_args()
    try:
        if args.mode == "bootstrap":
            bootstrap(
                connection_factory(os.environ["CFPB_DEMO_ADMIN_DSN"], migration=True),
                os.environ["CFPB_DEMO_REVIEWER_PASSWORD"],
            )
        elif args.mode == "enable-model":
            hosted_nemotron.setup(
                connection_factory(os.environ["CFPB_DEMO_ADMIN_DSN"], migration=True),
                REVIEWER,
                RUNTIME_ROLE,
            )
        else:
            connect = connection_factory(os.environ["CFPB_DEMO_RUNTIME_DSN"])
            verify_runtime(connect)
            if args.mode == "status":
                print(json.dumps(queue_status(connect)))
            elif args.mode == "seed":
                seed(connect)
            elif args.mode == "seed-model":
                hosted_nemotron.seed(EvaluationStore(connect), REVIEWER)
            elif args.mode == "model-status":
                print(json.dumps(hosted_nemotron.status(connect, REVIEWER)))
            elif args.mode == "model-worker":
                key = os.environ["CFPB_OPENROUTER_API_KEY"].strip()
                if not key:
                    raise ValueError("OpenRouter key missing")
                print(
                    json.dumps(
                        step_evaluation(
                            EvaluationStore(connect),
                            lambda claim: hosted_nemotron.assess(claim, connect, key),
                            model_binding=NEMOTRON_MODEL,
                        )
                    )
                )
            elif args.mode == "worker":
                print(json.dumps(step_evaluation(EvaluationStore(connect))))
            else:
                app = application(connect, os.environ["CFPB_DEMO_HOSTNAME"])
                uvicorn.run(app, host="0.0.0.0", port=8080, proxy_headers=False, access_log=False)
    except (KeyError, ValueError, psycopg.Error):
        print("CFPB Azure exercise startup refused.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
