"""Review-desk UI regressions: the shipped asset in a fake DOM, and optionally in a real browser.

Both use invented cases and an in-process fake v2 API. Neither touches a provider, database or
network beyond loopback. The browser journey runs only where Playwright and Edge or Chromium exist.
"""

import json
import shutil
import subprocess
import threading
import time
from datetime import UTC, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import unquote

import pytest

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "projects/cfpb-triage/src/cfpb_triage/web"
CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self'; "
    "frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
)


def test_desk_asset_session_and_review_regressions() -> None:
    node = shutil.which("node")
    assert node is not None, "Node is required by the existing browser-regression contract"
    result = subprocess.run(
        [node, str(ROOT / "tests/cfpb_evaluation_desk_test.cjs")],
        cwd=ROOT,
        text=True,
        capture_output=True,
        timeout=30,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "zero network calls" in result.stdout


def test_desk_markup_keeps_decisions_unset_and_has_no_inline_code() -> None:
    page = (WEB / "evaluation.html").read_text(encoding="utf-8")
    script = (WEB / "evaluation.js").read_text(encoding="utf-8")
    for field in ("scope", "priority", "ambiguity"):
        start = page.index(f'id="{field}"')
        first = page[start:].index("<option")
        assert page[start + first :].startswith('<option value="">'), field
    assert "<script>" not in page and " on" + "click=" not in page and "style=" not in page
    for banned in ("innerHTML", "outerHTML", "insertAdjacentHTML", "localStorage", "eval("):
        assert banned not in script
    # Timer storage is numbers only; narratives and decisions stay in memory.
    store = script[script.index("function storeTimer") : script.index("function readStoredTimer")]
    assert "narrative" not in store and "quote" not in store and "final" not in store


def _cases() -> dict[str, dict[str, Any]]:
    transfer = (
        "Invented example. Someone moved $900 out of my checking account without my permission "
        "and the bank has not answered. I need this reviewed."
    )
    recipe = "Invented example. Please send me a recipe for banana bread with walnuts."
    suggestion = {
        "scope": "in_scope",
        "action": "review_required",
        "reason": "risk_or_ambiguity",
        "prediction": {
            "product": "Checking or savings account",
            "issue": "Unauthorized transaction",
            "priority": "elevated",
            "ambiguity": "clear",
            "confidence": 0.8,
            "evidence": [{"start": 0, "end": 1, "text": "moved $900 out of my checking account"}],
        },
        "attempts": [{"route": "cheap", "model": "invented", "output": {"quotes": []}}],
    }
    unrelated = {
        "scope": "out_of_scope",
        "action": "review_required",
        "reason": "scope_uncertain",
        "prediction": None,
        "attempts": [
            {
                "route": "cheap",
                "model": "invented",
                "output": {"quotes": ["recipe for banana bread"]},
            }
        ],
    }
    created = (datetime.now(UTC) - timedelta(hours=3)).isoformat()
    rows = [
        ("a" * 64, "assisted", "Transfer dispute", transfer, suggestion),
        ("b" * 64, "manual", "Manual transfer", transfer, None),
        ("c" * 64, "assisted", "Recipe request", recipe, unrelated),
    ]
    return {
        case_id: {
            "case_id": case_id,
            "arm": arm,
            "label": label,
            "narrative": narrative,
            "result": result,
            "version": 1,
            "final_result": None,
            "accepted_at": None,
            "work_started": None,
            "work_kind": None,
            "active_seconds": 0.0,
            "created_at": created,
            "measurement_basis": "invented",
        }
        for case_id, arm, label, narrative, result in rows
    }


class FakeDesk:
    """Loopback v2 API double with server-side interval checks like EvaluationStore.work."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.live, self.replay = _cases(), _cases()
        self.commands: dict[str, int] = {}
        self.posts: list[tuple[str, dict[str, Any]]] = []
        self.started_wall: dict[str, float] = {}
        self.replay_session = False

    def row(self, c: dict[str, Any]) -> dict[str, Any]:
        extra: dict[str, Any] = {}
        if c["arm"] == "assisted" and c["result"]:
            prediction = c["result"].get("prediction") or {}
            extra = {
                "reason": c["result"]["reason"],
                "scope": c["result"]["scope"],
                "priority": prediction.get("priority"),
            }
        status = "accepted" if c["accepted_at"] else "in_progress" if c["work_started"] else "ready"
        return {
            "case_id": c["case_id"],
            "version": c["version"],
            "arm": c["arm"],
            "accepted_at": c["accepted_at"],
            "label": c["label"],
            "status": status,
            "review_reason": (c["result"] or {}).get("reason") if c["arm"] == "assisted" else None,
            "created_at": c["created_at"],
            "measurement_basis": c["measurement_basis"],
            **extra,
        }

    def snapshot(self, c: dict[str, Any], replay: bool) -> dict[str, Any]:
        taxonomy = {
            "pairs": {
                "Checking or savings account": ["Unauthorized transaction", "Fees"],
                "Credit card": ["Billing dispute"],
            }
        }
        extra = (
            {"source": "recorded_replay", "source_note": "Recorded output. No new model call."}
            if replay and c["arm"] == "assisted"
            else {}
        )
        return {
            "case_id": c["case_id"],
            "version": c["version"],
            "arm": c["arm"],
            "label": c["label"],
            "measurement_basis": c["measurement_basis"],
            "work_kind": c["work_kind"],
            "complaint": {"case_id": c["case_id"], "narrative": c["narrative"]},
            "taxonomy": taxonomy,
            "result": c["result"] if c["arm"] == "assisted" else None,
            "final_result": c["final_result"],
            "accepted_at": c["accepted_at"],
            "active_seconds": c["active_seconds"],
            "work_started": c["work_started"],
            **extra,
        }

    def handle(self, method: str, path: str, body: Any) -> tuple[int, Any]:
        with self.lock:
            if path == "/api/session":
                return 403, {"error": "denied"}
            if path == "/api/login":
                return 200, {"username": body["username"], "role": "reviewer", "tenant_id": "demo"}
            if path == "/api/logout":
                return 200, {"signed_out": True}
            parts = path.strip("/").split("/")
            if (
                parts[:2] != ["api", "v2"]
                or len(parts) < 3
                or parts[2] not in ("evaluation", "replay")
            ):
                return 404, {"error": "missing"}
            replay = parts[2] == "replay"
            cases = self.replay if replay else self.live
            if replay and len(parts) == 3 and method == "POST":
                self.replay = cases = _cases()
                self.replay_session = True
            if replay and not self.replay_session:
                return 404, {"error": "no replay session"}
            if len(parts) == 3:
                return 200, {"cases": [self.row(c) for c in cases.values()]}
            c = cases.get(unquote(parts[3]))
            if c is None:
                return (404, {"error": "missing"}) if replay else (403, {"error": "denied"})
            if len(parts) == 4:
                return 200, self.snapshot(c, replay)
            self.posts.append((path, body))
            if body["command_id"] in self.commands:
                return 200, {"version": self.commands[body["command_id"]]}
            if body["expected_version"] != c["version"] or c["accepted_at"]:
                return 409, {"error": "conflict"}
            op, key = body["operation"], path
            if op == "start":
                if c["work_started"]:
                    return 409, {"error": "conflict"}
                c["work_started"], c["work_kind"] = datetime.now(UTC).isoformat(), body["work_kind"]
                self.started_wall[key] = time.monotonic()
            elif op != "visible":
                interval = time.monotonic() - self.started_wall.get(key, time.monotonic())
                if not c["work_started"] or not 0 <= body["active_seconds"] <= interval:
                    return 400, {"error": "interval"}
                c["active_seconds"] += body["active_seconds"]
                c["work_started"] = c["work_kind"] = None
                if op in ("correct", "accept"):
                    final = body["final"]
                    for quote in final["quotes"]:
                        if c["narrative"].count(quote) != 1:
                            return 400, {"error": "quote"}
                    c["final_result"] = final
                if op == "accept":
                    c["accepted_at"] = datetime.now(UTC).isoformat()
            if op != "visible":
                c["version"] += 1
            self.commands[body["command_id"]] = c["version"]
            return 200, {"version": c["version"]}


def _serve(desk: FakeDesk) -> ThreadingHTTPServer:
    static = {
        "/evaluation": ("evaluation.html", "text/html"),
        "/evaluation.js": ("evaluation.js", "text/javascript"),
        "/evaluation.css": ("evaluation.css", "text/css"),
        "/assets/console.css": ("console.css", "text/css"),
    }

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args: Any) -> None:
            return

        def reply(self, status: int, data: bytes, kind: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Security-Policy", CSP)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> None:
            if self.path == "/favicon.ico":
                return self.reply(204, b"", "image/x-icon")
            if self.path in static:
                name, kind = static[self.path]
                data = (WEB / name).read_bytes()
                if name == "evaluation.html":
                    data = data.replace(b"__CSRF_COOKIE__", b"cfpb_triage_csrf_test")
                return self.reply(200, data, kind)
            status, value = desk.handle("GET", self.path, None)
            self.reply(status, json.dumps(value).encode(), "application/json")

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(length) or b"{}")
            status, value = desk.handle("POST", self.path, body)
            self.reply(status, json.dumps(value).encode(), "application/json")

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def test_real_browser_review_journey() -> None:
    sync_api = pytest.importorskip("playwright.sync_api")
    desk = FakeDesk()
    server = _serve(desk)
    origin = f"http://127.0.0.1:{server.server_address[1]}"
    errors: list[str] = []
    try:
        with sync_api.sync_playwright() as pw:
            try:
                browser = pw.chromium.launch(channel="msedge")
            except Exception:  # noqa: BLE001 - fall back to a bundled Chromium if installed
                try:
                    browser = pw.chromium.launch()
                except Exception as error:  # noqa: BLE001
                    pytest.skip(f"no browser available: {error}")
            page = browser.new_page()
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(origin + "/evaluation")
            page.fill("input[name=username]", "invented-reviewer")
            page.fill("input[name=password]", "invented password")
            page.click("text=Sign in")
            page.wait_for_selector("#assignments li")
            queue = page.inner_text("#assignments")
            assert "Transfer dispute" in queue and "3 h old" in queue
            assert "Suggested priority: Elevated" in queue
            manual_row = page.locator("#assignments li", has_text="Manual transfer").inner_text()
            assert "Elevated" not in manual_row

            page.click("text=Manual transfer")
            page.wait_for_selector("#blind-note:not([hidden])")
            assert page.is_hidden("#suggestion")
            assert page.locator("#narrative mark").count() == 0

            page.click("text=Transfer dispute")
            page.wait_for_selector("#suggestion:not([hidden])")
            assert page.input_value("#scope") == "" and page.input_value("#priority") == ""
            assert page.locator("#narrative mark").count() == 1
            page.click("#adopt")
            assert page.input_value("#priority") == "elevated"
            page.select_option("#priority", "uncertain")
            assert "Changed from suggestion" in page.inner_text("#priority-origin")
            started = time.monotonic()
            page.click("#start")
            page.wait_for_selector("#pause:not([disabled])")
            for _ in range(3):
                page.mouse.move(200, 200)
                page.wait_for_timeout(700)
                page.mouse.move(220, 240)
                page.wait_for_timeout(700)
            assert page.input_value("#priority") == "uncertain"
            page.click("#accept")
            assert "Confirm that you reviewed" in page.inner_text("#form-problem")
            page.check("#confirm-risk")
            page.check("#confirm-evidence")
            page.click("#accept")
            try:
                page.wait_for_selector("#message:has-text('Final triage accepted')", timeout=10000)
            except Exception as error:  # noqa: BLE001 - attach the visible state to the failure
                raise AssertionError(
                    page.inner_text("#message")
                    + " | "
                    + page.inner_text("#form-problem")
                    + " | "
                    + repr(desk.posts[-3:])
                ) from error
            assert page.is_disabled("#accept") and page.is_disabled("#scope")
            path, accepted = next(p for p in reversed(desk.posts) if p[1]["operation"] == "accept")
            assert path.startswith("/api/v2/evaluation/")
            assert accepted["final"]["classification"]["priority"] == "uncertain"
            # The fake server already rejects time beyond its open interval; under load the
            # journey can be slow, so bound by observed wall time rather than a fixed figure.
            assert 1 <= accepted["active_seconds"] <= time.monotonic() - started

            page.click("text=Recipe request")
            page.wait_for_selector("#adopt:not([disabled])")
            page.click("#adopt")
            assert page.input_value("#scope") == "out_of_scope"
            assert page.is_disabled("#product")

            page.click("#mode-replay")
            page.wait_for_selector("#message:has-text('Choose Start or reset recorded demo')")
            assert page.locator("#assignments li").count() == 0
            page.click("#reset-replay")
            page.wait_for_selector("#assignments li")
            page.click("text=Transfer dispute")
            page.wait_for_selector("#provenance:not([hidden])")
            assert "No new model call" in page.inner_text("#provenance")
            page.click("#reset-replay")
            page.wait_for_selector("#message:has-text('Recorded demo reset')")
            assert page.is_hidden("#case")

            page.click("#logout")
            page.wait_for_selector("#login:not([hidden])")
            assert page.inner_text("#narrative") == ""
            assert page.evaluate("sessionStorage.length") == 0
            browser.close()
    finally:
        server.shutdown()
    # The signed-out session probe returns 403 by design; CSP and script errors still fail.
    assert not [e for e in errors if not e.startswith("Failed to load resource")], errors
    assert all(not p.startswith("/api/v2/evaluation/") for p, b in desk.posts if "replay" in p)
