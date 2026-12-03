"""Run the operating exercise through the protected HTTP and PostgreSQL paths."""

import psycopg
import pytest
from cfpb_triage import hosted_demo
from cfpb_triage.evaluation_store import EvaluationStore
from cfpb_triage.evaluation_worker import step_evaluation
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


def test_hosted_exercise_bootstrap_and_reviewer_receipt(app):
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
    with pytest.raises(psycopg.errors.InsufficientPrivilege), runtime() as connection:
        connection.execute("DELETE FROM cfpb_eval.events")
