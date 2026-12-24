"""Run the operating exercise through the protected HTTP and PostgreSQL paths."""

import json
from decimal import Decimal

import psycopg
import pytest
from agent_harness.contracts import ModelMessage, ModelResponse, Usage
from cfpb_triage import hosted_demo, hosted_nemotron
from cfpb_triage.evaluation_store import EvaluationStore
from cfpb_triage.evaluation_worker import step_evaluation
from cfpb_triage.scope_routing import NEMOTRON_MODEL
from fastapi.testclient import TestClient
from test_cfpb_desk_state import app as app

from cfpb_operations_exercise import Scenario, run_exercise


def test_scripted_reviewer_resolves_authored_cases_and_keeps_unknowns_in_queue(app):
    server, trial, *_ = app
    report = run_exercise(
        server,
        trial.workspace_key,
        (Scenario("archive", "Invented archive fixture.", None),),
        ("a" * 64,),
    )
    assert report["provider_calls"] == 0 and report["qualification"] is False
    for outcome in report["arms"].values():
        assert (outcome["scheduled"], outcome["accepted"], outcome["unresolved"]) == (8, 5, 3)
        assert outcome["observed_human_savings_seconds"] is None
    assert report["arms"]["assisted"]["candidate_missed_escalations_in_authored_cases"] == 1
    assert report["arms"]["assisted"]["scripted_correction_seconds"] == 35


def test_hosted_exercise_bootstrap_and_reviewer_receipt(app, monkeypatch):
    server, *_ = app
    password = "invented-hosted-postgres-test-password"
    reviewer_password = "invented-hosted-reviewer-test-password"
    with server.connect() as admin:
        admin.execute(
            "CREATE ROLE cfpb_demo_runtime LOGIN CONNECTION LIMIT 4 "
            "PASSWORD 'invented-hosted-postgres-test-password'"
        )
        admin.execute("CREATE DATABASE cfpb_demo")
        admin.execute("REVOKE CONNECT, TEMPORARY ON DATABASE cfpb_demo FROM PUBLIC")
        admin.execute("GRANT CONNECT ON DATABASE cfpb_demo TO cfpb_demo_runtime")

    def migration():
        connection = server.connect("cfpb_demo")
        connection.autocommit = False
        return connection

    def runtime():
        return psycopg.connect(
            host="127.0.0.1",
            port=server.port,
            user="cfpb_demo_runtime",
            password=password,
            dbname="cfpb_demo",
            connect_timeout=5,
        )

    hosted_demo.bootstrap(migration, reviewer_password)
    with pytest.raises(ValueError, match="already exist"):
        hosted_demo.bootstrap(migration, reviewer_password)
    hosted_demo.verify_runtime(runtime)
    hosted_demo.seed(runtime)
    with pytest.raises(psycopg.errors.UniqueViolation):
        hosted_demo.seed(runtime)
    status = hosted_demo.queue_status(runtime)
    assert status["pending_review"] == status["unfinished_jobs"] == 1
    assert status["oldest_pending_seconds"] is not None
    store = EvaluationStore(runtime)
    assert step_evaluation(store) == {"claimed": True, "published": True}
    assert step_evaluation(store) == {"claimed": False, "published": False}
    assert hosted_demo.queue_status(runtime)["unfinished_jobs"] == 0

    for _ in range(2):
        hosted_nemotron.setup(migration, hosted_demo.REVIEWER, hosted_demo.RUNTIME_ROLE)
        hosted_nemotron.seed(store, hosted_demo.REVIEWER)
    assert step_evaluation(store) == {"claimed": False, "published": False}
    attempts = []

    def complete(key, request):
        assert key == "invented"
        narrative = json.loads(request.messages[-1].content)["narrative"]
        item = next(case for case in hosted_nemotron.CASES if case.narrative == narrative)
        with runtime() as connection:
            assert connection.execute(
                "SELECT request_sha256 FROM cfpb_eval.nemotron_attempts WHERE case_id=%s",
                (item.case_id,),
            ).fetchone() == (request.fingerprint(),)
        attempts.append(item.case_id)
        in_scope = item == hosted_nemotron.CASES[0]
        classification = None
        if in_scope:
            classification = {
                "schema_version": 1,
                "product": "Checking account",
                "issue": "Unauthorized transfer",
                "priority": "elevated",
                "ambiguity": "clear",
                "confidence": 1,
                "quotes": [narrative],
            }
        return ModelResponse(
            provider=request.provider,
            model=request.model,
            model_revision=request.model,
            output=ModelMessage(
                role="assistant",
                content=json.dumps(
                    {
                        "schema_version": 2,
                        "scope": "in_scope" if in_scope else "out_of_scope",
                        "confidence": 1,
                        "quotes": [narrative],
                        "classification": classification,
                    }
                ),
            ),
            finish_reason="stop",
            usage=Usage(
                model_calls=1,
                input_tokens=40,
                output_tokens=20,
                cost=Decimal(0),
                cost_currency="USD",
            ),
        )

    monkeypatch.setattr(hosted_nemotron, "complete", complete)

    def duplicate_assessment(claim):
        first = hosted_nemotron.assess(claim, runtime, "invented")
        second = hosted_nemotron.assess(claim, runtime, "invented")
        assert second.attempts[-1].failure == "budget_exhausted"
        return first

    for step in range(3):
        processing = step < 2
        assert step_evaluation(
            store,
            duplicate_assessment,
            model_binding=NEMOTRON_MODEL,
        ) == {"claimed": processing, "published": processing}
    assert sorted(attempts) == sorted(case.case_id for case in hosted_nemotron.CASES)
    receipt = hosted_nemotron.status(runtime, hosted_demo.REVIEWER)
    assert receipt["reserved_attempts"] == receipt["published"] == 2
    assert receipt["reserved_unpublished"] == receipt["published_failures"] == 0
    assert all(case["failure"] is None and not case["accepted"] for case in receipt["cases"])
    assert {case["scope"] for case in receipt["cases"]} == {"in_scope", "out_of_scope"}
    with pytest.raises(psycopg.errors.InsufficientPrivilege), runtime() as connection:
        connection.execute("DELETE FROM cfpb_eval.nemotron_attempts")

    hostname = "cfpb-demo.some-region.canadacentral.azurecontainerapps.io"
    origin = "https://" + hostname
    with TestClient(hosted_demo.application(runtime, hostname), base_url=origin) as client:
        assert client.get("/health/ready").status_code == 200
        path = "/api/v2/evaluation/" + hosted_demo.REVIEWER.case_ids[0]
        assert client.get(path).status_code == 403
        assert (
            client.post(
                "/api/login",
                headers={"Origin": origin},
                json={"username": hosted_demo.REVIEWER.username, "password": reviewer_password},
            ).status_code
            == 200
        )
        stored = client.get(path).json()
        assert stored["result"]["action"] == "review_required"
        assert stored["result"]["attempts"][0]["model"] == "no-provider-dispatch"
        for case in hosted_nemotron.CASES:
            protected = client.get("/api/v2/evaluation/" + case.case_id)
            assert protected.status_code == 200
            result = protected.json()["result"]
            assert result["action"] == "review_required"
            assert result["attempts"][0]["model"] == NEMOTRON_MODEL

    with pytest.raises(psycopg.errors.InsufficientPrivilege), runtime() as connection:
        connection.execute("DELETE FROM cfpb_eval.events")
