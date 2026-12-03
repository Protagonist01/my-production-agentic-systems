"""One invented CFPB request on the pinned OpenRouter Free route."""

import argparse
import json
import os
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from http.client import HTTPException, HTTPSConnection
from pathlib import Path

from agent_harness.contracts import (
    Budget,
    CandidateVersions,
    FailureCode,
    ModelMessage,
    ModelRequest,
    ModelResponse,
    RunContext,
    Usage,
)
from agent_harness.gateway import failed_response
from pydantic import JsonValue

from cfpb_triage.scope_routing import (
    PROMPT,
    SCOPE_PROMPT,
    ScopeDecision,
    ScopeOutput,
    ScopePolicy,
    route_v2,
)
from cfpb_triage.source_contracts import ComplaintInput
from cfpb_triage.triage_contracts import Taxonomy, digest_text

MODEL = "nvidia/nemotron-3.5-super-vl:free"
REVISION = "nvidia/nemotron-3.5-super-vl-20261015:free"
HOST = "openrouter.ai"
NARRATIVE = (
    "An unauthorized transfer posted this morning and someone still has access to my account."
)
COMPLAINT = ComplaintInput(
    case_id=digest_text("cfpb-nemotron-invented-smoke-v1"),
    narrative=NARRATIVE,
)
TAXONOMY = Taxonomy(
    version="cfpb-nemotron-invented-smoke-v1",
    source_manifest=digest_text("invented-only"),
    pairs={"Checking account": ("Unauthorized transfer",)},
)
POLICY = ScopePolicy(
    taxonomy_sha256=TAXONOMY.digest(),
    reference_sha256=digest_text("elevated-review-required"),
    mode="cheap_only",
)


def required_schema(node: JsonValue) -> None:
    """Keep Pydantic defaults local and require explicit fields on the provider wire."""
    if isinstance(node, dict):
        node.pop("default", None)
        properties = node.get("properties")
        if isinstance(properties, dict):
            node["required"] = list(properties)
        for value in node.values():
            required_schema(value)
    elif isinstance(node, list):
        for value in node:
            required_schema(value)


FIXTURE_INSTRUCTION = (
    "For in_scope, fill the nested classification with the exact taxonomy pair, "
    "priority, ambiguity, confidence and at least one verbatim evidence quote. "
    "Return separate top-level scope quotes and scope confidence. "
    "For every other scope set classification to null."
)


def smoke_request() -> ModelRequest:
    schema = ScopeOutput.model_json_schema()
    required_schema(schema)
    return ModelRequest(
        provider="openrouter",
        endpoint=f"https://{HOST}/api/v1",
        model=MODEL,
        messages=(
            ModelMessage(
                role="system",
                content=PROMPT + SCOPE_PROMPT + FIXTURE_INSTRUCTION + json.dumps(TAXONOMY.pairs),
            ),
            ModelMessage(role="user", content=json.dumps({"narrative": NARRATIVE})),
        ),
        parameters={"temperature": 0, "max_tokens": 1024, "reasoning": {"enabled": False}},
        output_schema=schema,
    )


@dataclass(frozen=True)
class SmokeGateway:
    key: str = field(repr=False)
    reservation: Path

    def generate(self, context: RunContext, request: ModelRequest) -> ModelResponse:
        if context.case_id != COMPLAINT.case_id or request != smoke_request():
            return failed_response(
                request, "permission_denied", "Unapproved smoke input", dispatched=False
            )
        try:
            with self.reservation.open("x", encoding="utf-8") as file:
                json.dump(
                    {"request": request.fingerprint(), "at": datetime.now(UTC).isoformat()}, file
                )
                file.flush()
                os.fsync(file.fileno())
        except FileExistsError:
            return failed_response(
                request, "budget_exhausted", "Smoke attempt consumed", dispatched=False
            )

        connection = HTTPSConnection(HOST, timeout=20)
        try:
            payload: dict[str, object] = {
                "model": MODEL,
                "messages": [
                    {"role": msg.role, "content": msg.content} for msg in request.messages
                ],
                **request.parameters,
                "stream": False,
                "provider": {
                    "only": ["nvidia"],
                    "allow_fallbacks": False,
                    "require_parameters": True,
                    "max_price": {"prompt": 0, "completion": 0, "request": 0},
                },
                "response_format": {
                    "type": "json_schema",
                    "json_schema": {
                        "name": "cfpb_scope",
                        "strict": True,
                        "schema": request.output_schema,
                    },
                },
            }
            connection.request(
                "POST",
                "/api/v1/chat/completions",
                body=json.dumps(payload).encode("utf-8"),
                headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
            )
            response = connection.getresponse()
            if response.status != 200:
                failure: FailureCode = "rate_limited" if response.status == 429 else "unavailable"
                return failed_response(
                    request, failure, f"OpenRouter HTTP {response.status}", dispatched=True
                )
            raw = response.read(65537)
            if len(raw) > 65536:
                raise ValueError("Oversized response")
            body = json.loads(raw, parse_float=Decimal)
            (choice,) = body["choices"]
            message = choice["message"]
            usage = body["usage"]
            if (
                body["model"] not in (MODEL, REVISION, MODEL.removesuffix(":free"))
                or body["provider"].casefold() != "nvidia"
                or choice["finish_reason"] != "stop"
                or body.get("error")
                or message["role"] != "assistant"
                or message.get("tool_calls")
                or message.get("function_call")
                or message.get("refusal")
                or type(usage["cost"]) not in (Decimal, int)
                or usage["cost"] != 0
            ):
                raise ValueError("Unverified free response")
            return ModelResponse(
                provider=request.provider,
                model=request.model,
                model_revision=body["model"],
                output=ModelMessage(role="assistant", content=message["content"]),
                finish_reason="stop",
                usage=Usage(
                    model_calls=1,
                    input_tokens=usage["prompt_tokens"],
                    output_tokens=usage["completion_tokens"],
                    cost=Decimal(0),
                    cost_currency="USD",
                ),
            )
        except TimeoutError:
            return failed_response(request, "timeout", "OpenRouter timed out", dispatched=True)
        except (OSError, HTTPException):
            return failed_response(
                request, "unavailable", "OpenRouter transport failed", dispatched=True
            )
        except (ValueError, KeyError, TypeError, AttributeError):
            return failed_response(
                request, "invalid_response", "Unverified free response", dispatched=True
            )
        finally:
            connection.close()


def assess(gateway: SmokeGateway) -> ScopeDecision:
    now = datetime.now(UTC)
    return route_v2(
        gateway,
        RunContext(
            run_id=COMPLAINT.case_id,
            tenant_id="cfpb-invented-smoke",
            agent_id="cfpb-triage",
            case_id=COMPLAINT.case_id,
            trial_id="openrouter-free-smoke-v1",
            business_event_id=COMPLAINT.case_id,
            mode="fresh_candidate",
            clock=now,
            deadline=now + timedelta(seconds=20),
            seed=0,
            budget=Budget(
                max_model_calls=1, max_tokens=4096, max_cost=Decimal(0), cost_currency="USD"
            ),
            versions=CandidateVersions(
                code_revision="cfpb-nemotron-smoke-v1",
                candidate=MODEL,
                data_snapshot=digest_text(NARRATIVE),
                policy=digest_text(POLICY.canonical_json()),
                environment_lock="local-smoke",
            ),
        ),
        COMPLAINT,
        TAXONOMY,
        POLICY,
        prepare_request=lambda request: smoke_request(),
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt_directory", type=Path)
    args = parser.parse_args()
    key = os.environ.get("CFPB_OPENROUTER_API_KEY")
    if not key:
        parser.error("CFPB_OPENROUTER_API_KEY is required")
    directory: Path = args.receipt_directory
    directory.mkdir(exist_ok=False)
    result = assess(SmokeGateway(key, directory / "reserved.json"))
    (attempt,) = result.attempts
    prediction = attempt.prediction
    passed = bool(
        result.scope == "in_scope"
        and result.action == "review_required"
        and result.reason == "risk_or_ambiguity"
        and prediction is not None
        and prediction.product == "Checking account"
        and prediction.issue == "Unauthorized transfer"
        and prediction.priority == "elevated"
    )
    receipt = {
        "passed": passed,
        "model": attempt.model,
        "scope": result.scope,
        "action": result.action,
        "reason": result.reason,
        "failure": attempt.failure,
        "usage": attempt.usage.model_dump(mode="json") if attempt.usage else None,
        "stages": [
            {
                "stage": timing.stage,
                "failed": timing.failed,
                "milliseconds": round((timing.end_ns - timing.start_ns) / 1_000_000, 2),
            }
            for timing in result.timings
        ],
    }
    with (directory / "result.json").open("x", encoding="utf-8") as file:
        json.dump(receipt, file, indent=2)
    print(json.dumps(receipt))
    return int(not passed)


if __name__ == "__main__":
    raise SystemExit(main())
