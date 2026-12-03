"""Hosted exercise transport and origin behavior with invented identities."""

from typing import Any

import psycopg
import pytest
from cfpb_triage import hosted_demo
from cfpb_triage.desk_api import create_app
from cfpb_triage.desk_auth import AuthStore
from cfpb_triage.desk_store import DeskStore
from fastapi.testclient import TestClient

HOSTNAME = "cfpb-demo.some-region.canadacentral.azurecontainerapps.io"
ORIGIN = f"https://{HOSTNAME}"


def test_hosted_desk_checks_readiness_and_uses_secure_cookies(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def offline() -> Any:
        raise psycopg.OperationalError("invented unavailable database")

    def authenticated(self: AuthStore, username: str, password: str) -> Any:
        return "invented-session", "invented-csrf", hosted_demo.REVIEWER

    monkeypatch.setattr(AuthStore, "login", authenticated)
    app = hosted_demo.application(offline, HOSTNAME)
    with TestClient(app, base_url=ORIGIN) as client:
        assert client.get("/health/live").status_code == 200
        assert client.get("/health/ready").status_code == 503
        assert client.get("/api/v2/evaluation").status_code == 403
        assert client.get("/health/live", headers={"Host": "wrong.invalid"}).status_code == 403
        login = {"username": "cfpb-demo-reviewer", "password": "invented-password"}
        assert (
            client.post(
                "/api/login", json=login, headers={"Origin": "http://" + HOSTNAME}
            ).status_code
            == 403
        )
        result = client.post("/api/login", json=login, headers={"Origin": ORIGIN})
        assert result.status_code == 200
        cookies = result.headers.get_list("set-cookie")
        assert len(cookies) == 2
        assert all("Secure" in cookie and "SameSite=strict" in cookie for cookie in cookies)
        assert "HttpOnly" in next(cookie for cookie in cookies if "triage_session_" in cookie)


def test_loopback_default_and_dedicated_azure_connection_options() -> None:
    def offline() -> Any:
        raise psycopg.OperationalError

    with pytest.raises(ValueError, match="origin"):
        create_app(DeskStore(offline), AuthStore(offline), origin=ORIGIN, trial_id="local")
    with pytest.raises(ValueError, match="hostname"):
        hosted_demo.application(offline, "some-other-host.invalid")
    conninfo = (
        "host=fictional.postgres.database.azure.com user=cfpb_demo_runtime "
        "dbname=cfpb_demo sslmode=verify-full password=invented"
    )
    assert callable(hosted_demo.connection_factory(conninfo))
    with pytest.raises(ValueError, match="dedicated"):
        hosted_demo.connection_factory(conninfo, migration=True)
    with pytest.raises(ValueError, match="dedicated"):
        hosted_demo.connection_factory(conninfo.replace("dbname=cfpb_demo", "dbname=other"))
    with pytest.raises(ValueError, match="verified TLS"):
        hosted_demo.connection_factory(conninfo.replace("verify-full", "require"))
