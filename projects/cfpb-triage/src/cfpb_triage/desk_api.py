"""Origin-bound CFPB reviewer API; browser inputs never carry authority."""

import hashlib
import json
from importlib.resources import files
from typing import Annotated, Any
from urllib.parse import urlsplit

import psycopg
from agent_harness.contracts import Contract
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, Response
from pydantic import Field
from starlette.middleware.base import RequestResponseEndpoint
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from cfpb_triage.desk_auth import SESSION_SECONDS, AuthStore
from cfpb_triage.desk_contracts import Principal, QueueCommand, StateChanged
from cfpb_triage.desk_store import DeskStore
from cfpb_triage.evaluation_store import EvaluationStore, WorkCommand
from cfpb_triage.measurement import CURRENT, Profiler


class Login(Contract):
    username: Annotated[str, Field(min_length=1, max_length=64)]
    password: Annotated[str, Field(min_length=1, max_length=128)]


class BodyLimit:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            body.extend(message.get("body", b""))
            if len(body) > 16_384:
                await JSONResponse({"error": "request_too_large"}, status_code=413)(
                    scope, receive, send
                )
                return
            if not message.get("more_body", False):
                break
        consumed = False

        async def limited() -> Message:
            nonlocal consumed
            if consumed:
                return await receive()
            consumed = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        await self.app(scope, limited, send)


def create_app(
    service: DeskStore,
    auth: AuthStore,
    *,
    origin: str,
    trial_id: str,
    evaluation: EvaluationStore | None = None,
    hosted_demo: bool = False,
) -> FastAPI:
    parsed = urlsplit(origin)
    hostname = parsed.hostname
    local = parsed.scheme == "http" and hostname in ("127.0.0.1", "localhost")
    hosted = (
        parsed.scheme == "https"
        and bool(hostname)
        and parsed.port is None
        and parsed.netloc == hostname
    )
    if (
        hostname is None
        or not (hosted if hosted_demo else local)
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
        or parsed.path not in ("", "/")
    ):
        raise ValueError("explicit loopback or hosted HTTPS origin required")
    origin = origin.rstrip("/")
    suffix = hashlib.sha256(trial_id.encode()).hexdigest()[:12]
    cookie, csrf_cookie = "cfpb_triage_session_" + suffix, "cfpb_triage_csrf_" + suffix
    app = FastAPI(title="CFPB evidence desk", docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(BodyLimit)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=[hostname])

    def same_origin(request: Request) -> None:
        if (
            request.headers.get("origin") != origin
            or request.headers.get("host") != parsed.netloc
            or request.headers.get("sec-fetch-site") not in (None, "same-origin", "none")
        ):
            raise PermissionError("request origin denied")

    def principal(request: Request, *, mutation: bool = False) -> Principal:
        if mutation:
            same_origin(request)
        csrf = request.headers.get("x-csrf-token") if mutation else None
        if mutation and not csrf:
            raise PermissionError("request verification required")
        user = auth.authenticate(request.cookies.get(cookie, ""), csrf)
        request.state.authenticated_user = user
        return user

    @app.middleware("http")
    async def headers(request: Request, call_next: RequestResponseEndpoint) -> Response:
        if request.headers.get("host") != parsed.netloc:
            return JSONResponse({"error": "host_denied"}, status_code=403)
        response = await call_next(request)
        response.headers.update(
            {
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "Referrer-Policy": "no-referrer",
                "Content-Security-Policy": (
                    "default-src 'self'; script-src 'self'; style-src 'self'; "
                    "connect-src 'self'; img-src 'self'; frame-ancestors 'none'; "
                    "base-uri 'none'; form-action 'self'"
                ),
            }
        )
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, error: RequestValidationError) -> JSONResponse:
        return JSONResponse({"error": "invalid_request"}, status_code=422)

    @app.exception_handler(PermissionError)
    async def denied(request: Request, error: PermissionError) -> JSONResponse:
        return JSONResponse({"error": "access_or_session_denied"}, status_code=403)

    @app.exception_handler(LookupError)
    async def missing(request: Request, error: LookupError) -> JSONResponse:
        return JSONResponse({"error": "record_or_proposal_unavailable"}, status_code=404)

    @app.exception_handler(StateChanged)
    async def conflict(request: Request, error: StateChanged) -> JSONResponse:
        return JSONResponse({"error": "case_changed_refresh_before_retry"}, status_code=409)

    @app.exception_handler(ValueError)
    async def bad(request: Request, error: ValueError) -> JSONResponse:
        return JSONResponse({"error": "invalid_action"}, status_code=422)

    @app.exception_handler(psycopg.Error)
    async def unavailable(request: Request, error: psycopg.Error) -> JSONResponse:
        return JSONResponse(
            {"error": "state_service_unavailable_refresh_before_retry"}, status_code=503
        )

    @app.get("/")
    def index() -> HTMLResponse:
        return HTMLResponse(
            files("cfpb_triage")
            .joinpath("web/index.html")
            .read_text(encoding="utf-8")
            .replace("__CSRF_COOKIE__", csrf_cookie)
        )

    @app.get("/assets/{name}")
    def asset(name: str) -> Response:
        if name not in ("console.css", "console.js"):
            return Response(status_code=404)
        return Response(
            files("cfpb_triage").joinpath("web/" + name).read_bytes(),
            media_type="text/css" if name.endswith("css") else "text/javascript",
        )

    @app.get("/favicon.ico")
    def favicon() -> Response:
        return Response(status_code=204)

    @app.post("/api/login")
    def login(payload: Login, request: Request) -> JSONResponse:
        same_origin(request)
        token, csrf, user = auth.login(payload.username, payload.password)
        response = JSONResponse(
            {"username": user.username, "role": user.role, "tenant_id": user.tenant_id}
        )
        response.set_cookie(
            cookie,
            token,
            httponly=True,
            secure=hosted_demo,
            samesite="strict",
            max_age=SESSION_SECONDS,
            path="/",
        )
        response.set_cookie(
            csrf_cookie,
            csrf,
            httponly=False,
            secure=hosted_demo,
            samesite="strict",
            max_age=SESSION_SECONDS,
            path="/",
        )
        return response

    @app.post("/api/logout")
    def logout(request: Request) -> JSONResponse:
        principal(request, mutation=True)
        auth.logout(request.cookies.get(cookie, ""))
        response = JSONResponse({"signed_out": True})
        response.delete_cookie(cookie, secure=hosted_demo, httponly=True, samesite="strict")
        response.delete_cookie(csrf_cookie, secure=hosted_demo, samesite="strict")
        return response

    @app.get("/api/session")
    def session(request: Request) -> JSONResponse:
        user = principal(request)
        return JSONResponse(
            {"username": user.username, "role": user.role, "tenant_id": user.tenant_id}
        )

    @app.get("/api/cases")
    def cases(request: Request) -> JSONResponse:
        user = principal(request)
        rows = []
        for case_id in user.case_ids:
            try:
                row = service.snapshot(user, case_id)
            except LookupError:
                continue
            rows.append({key: row[key] for key in ("case_id", "version", "status")})
        return JSONResponse({"cases": rows})

    @app.get("/api/cases/{case_id}")
    def detail(case_id: str, request: Request) -> JSONResponse:
        return JSONResponse(service.snapshot(principal(request), case_id))

    @app.post("/api/cases/{case_id}/review")
    def enqueue(case_id: str, payload: dict[str, Any], request: Request) -> JSONResponse:
        user = principal(request, mutation=True)
        command = QueueCommand.model_validate_json(json.dumps(payload))
        return JSONResponse({"version": service.enqueue(user, case_id, command)})

    @app.get("/api/diagnostics")
    def diagnostics(request: Request) -> JSONResponse:
        from cfpb_triage.diagnostics import profile

        user = principal(request)
        rows = []
        for case_id in user.case_ids:
            try:
                rows.append(service.snapshot(user, case_id))
            except LookupError:
                continue
        return JSONResponse(profile(rows).model_dump(mode="json"))

    if evaluation is not None:

        @app.middleware("http")
        async def evaluation_timings(
            request: Request, call_next: RequestResponseEndpoint
        ) -> Response:
            profiler = Profiler()
            token = CURRENT.set(profiler)
            try:
                with profiler.span("receipt"):
                    response = await call_next(request)
                # Only authenticated, assigned case requests may create timing receipts.
                case = request.path_params.get("case_id")
                if (
                    request.url.path.startswith("/api/v2/evaluation/")
                    and case
                    and response.status_code < 400
                ):
                    user = getattr(request.state, "authenticated_user", None)
                    try:
                        if user is None:
                            raise PermissionError("timing identity missing")
                        evaluation.record_profile(user, str(case), tuple(profiler.rows))
                    except (PermissionError, LookupError, ValueError, psycopg.Error):
                        # Profiling failure must not turn an already committed action into
                        # an ambiguous HTTP500. Missing telemetry remains explicit.
                        response.headers["X-CFPB-Timing"] = "not-recorded"
                    else:
                        response.headers["X-CFPB-Timing"] = "recorded"
                return response
            finally:
                CURRENT.reset(token)

        @app.get("/evaluation")
        def evaluation_index() -> HTMLResponse:
            return HTMLResponse(
                files("cfpb_triage")
                .joinpath("web/evaluation.html")
                .read_text(encoding="utf-8")
                .replace("__CSRF_COOKIE__", csrf_cookie)
            )

        @app.get("/evaluation.js")
        def evaluation_asset() -> Response:
            return Response(
                files("cfpb_triage").joinpath("web/evaluation.js").read_bytes(),
                media_type="text/javascript",
            )

        @app.get("/evaluation.css")
        def evaluation_style() -> Response:
            return Response(
                files("cfpb_triage").joinpath("web/evaluation.css").read_bytes(),
                media_type="text/css",
            )

        from cfpb_triage.replay import Replay, summary

        replay = Replay()

        @app.post("/api/v2/replay")
        def reset_replay(request: Request, payload: dict[str, Any]) -> JSONResponse:
            user = principal(request, mutation=True)
            if payload:
                raise ValueError("empty reset required")
            return JSONResponse(replay.handle(user, request.cookies[cookie], reset=True))

        @app.get("/api/v2/replay")
        def replay_cases(request: Request) -> JSONResponse:
            return JSONResponse(replay.handle(principal(request), request.cookies[cookie]))

        @app.get("/api/v2/replay/{case_id}")
        def replay_detail(case_id: str, request: Request) -> JSONResponse:
            return JSONResponse(replay.handle(principal(request), request.cookies[cookie], case_id))

        @app.post("/api/v2/replay/{case_id}/work")
        def replay_work(case_id: str, request: Request, payload: dict[str, Any]) -> JSONResponse:
            user = principal(request, mutation=True)
            command = WorkCommand.model_validate_json(json.dumps(payload))
            return JSONResponse(replay.handle(user, request.cookies[cookie], case_id, command))

        @app.get("/api/v2/evaluation")
        def evaluation_cases(request: Request) -> JSONResponse:
            user = principal(request)
            rows = []
            for case_id in user.case_ids:
                try:
                    row = evaluation.evaluation_snapshot(user, case_id)
                except (LookupError, PermissionError):
                    continue
                rows.append(summary(row))
            return JSONResponse({"cases": rows})

        @app.get("/api/v2/evaluation/{case_id}")
        def evaluation_detail(case_id: str, request: Request) -> JSONResponse:
            return JSONResponse(evaluation.evaluation_snapshot(principal(request), case_id))

        @app.post("/api/v2/evaluation/{case_id}/work")
        def evaluation_work(
            case_id: str, payload: dict[str, Any], request: Request
        ) -> JSONResponse:
            user = principal(request, mutation=True)
            command = WorkCommand.model_validate_json(json.dumps(payload))
            return JSONResponse({"version": evaluation.work(user, case_id, command)})

    return app
