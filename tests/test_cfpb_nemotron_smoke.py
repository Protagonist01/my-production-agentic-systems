"""The explicit wire fields and reserve-before-send behavior are CFPB smoke boundaries."""

import json
from decimal import Decimal
from http import HTTPStatus
from pathlib import Path
from typing import Any

import pytest
from cfpb_triage import nemotron_smoke as smoke


@pytest.mark.parametrize("quote_valid", [True, False])
def test_nemotron_cannot_repeat_attempt_and_checks_verbatim_evidence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, quote_valid: bool
) -> None:
    seen: list[dict[str, Any]] = []
    reservation = tmp_path / "reserved.json"
    suspicious_quote = smoke.NARRATIVE if quote_valid else "paraphrased"
    classification = {
        "schema_version": 1,
        "product": "Checking account",
        "issue": "Unauthorized transfer",
        "priority": "elevated",
        "ambiguity": "clear",
        "confidence": 1,
        "quotes": [suspicious_quote],
    }

    class Connection:
        status = HTTPStatus.OK

        def __init__(self, hostname: str, timeout: int) -> None:
            assert hostname == "openrouter.ai"
            assert timeout == 20

        def request(self, method: str, path: str, body: bytes, headers: dict[str, str]) -> None:
            assert reservation.is_file()
            assert method == "POST"
            assert path == "/api/v1/chat/completions"
            assert headers["Authorization"] == "Bearer invented"
            seen.append(json.loads(body))

        def getresponse(self) -> "Connection":
            return self

        def read(self, limit: int) -> bytes:
            assert limit == 65537
            return json.dumps(
                {
                    "model": smoke.REVISION,
                    "provider": "NVIDIA",
                    "usage": {"cost": 0, "prompt_tokens": 40, "completion_tokens": 20},
                    "choices": [
                        {
                            "finish_reason": "stop",
                            "message": {
                                "role": "assistant",
                                "content": json.dumps(
                                    {
                                        "schema_version": 2,
                                        "scope": "in_scope",
                                        "confidence": 1,
                                        "quotes": [smoke.NARRATIVE],
                                        "classification": classification,
                                    }
                                ),
                            },
                        }
                    ],
                }
            ).encode("utf-8")

        def close(self) -> None:
            pass

    monkeypatch.setattr(smoke, "HTTPSConnection", Connection)
    gateway = smoke.SmokeGateway("invented", reservation)
    decision = smoke.assess(gateway)
    assert decision.action == "review_required"
    (attempt,) = decision.attempts
    assert attempt.usage is not None and attempt.usage.cost == Decimal(0)
    assert attempt.failure == (None if quote_valid else "invalid_response")
    assert decision.reason == ("risk_or_ambiguity" if quote_valid else "operational_failure")
    if not quote_valid:
        assert any(t.stage == "evidence_check" and t.failed for t in decision.timings)

    assert smoke.assess(gateway).attempts[0].failure == "budget_exhausted"
    (payload,) = seen
    assert payload["model"] == smoke.MODEL
    assert payload["provider"] == {
        "only": ["nvidia"],
        "allow_fallbacks": False,
        "require_parameters": True,
        "max_price": {"prompt": 0, "completion": 0, "request": 0},
    }
    assert json.loads(payload["messages"][-1]["content"]) == {"narrative": smoke.NARRATIVE}
    schema = payload["response_format"]["json_schema"]["schema"]
    assert set(schema["required"]) == set(schema["properties"])
    nested = schema["$defs"]["ExtractedPrediction"]
    assert set(nested["required"]) == set(nested["properties"])
