"""Verify local sources and rebuild benchmark inputs, labels and reduced predictions offline."""

import hashlib
import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from prior_auth_study_budget import pin
from revenue_schedule_comparison import evaluate
from revenue_signed_records_comparison import SOURCE_PINS, materialize

DATA = Path(__file__).resolve().parent / "docs/data"
MODEL = "nvidia/nemotron-3.5-super-vl:free"


def read(path: Path) -> Any:
    return json.loads(path.read_bytes())


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def rebuild(root: Path) -> dict[str, Any]:
    pilot = root / "public-schedule-pilot-2026-11-27-v1"
    signed = root / "signed-public-records-v1"
    prefix = "revenue-public-schedule-pilot-"
    pins = read(DATA / (prefix + "source-pins-v1.json"))
    for source in pins["sources"]:
        (pdf,) = pilot.rglob(source["filename"])
        require(
            hashlib.sha256(pdf.read_bytes()).hexdigest() == source["sha256"],
            "schedule source drift",
        )
    for name, sha in SOURCE_PINS.items():
        require(
            hashlib.sha256((signed / (name + ".pdf")).read_bytes()).hexdigest() == sha,
            "signed source drift",
        )
    # The archived runner predates typed inputs. Keep its historical code untouched.
    historical_cases: Callable[[], tuple[list[dict[str, Any]], dict[str, Any]]] = materialize
    cases, refs = historical_cases()
    cases = cases[1:]
    refs.pop("canary")
    inputs = read(DATA / (prefix + "inputs-v1.json"))
    labels = read(DATA / (prefix + "references-v1.json"))
    for row in labels:
        refs[row["id"]] = {k: v for k, v in row.items() if k.startswith("expected_")}
    families = {r["id"]: r["family"] for r in labels}
    families.update(
        {c["id"]: {"A": "colorado", "D": "denton", "P": "pinellas"}[c["id"][0]] for c in cases}
    )
    saved: dict[str, Any] = {}
    for folder, batch, offset in (
        (root / "public-schedule-nemotron-no-reasoning-v1", inputs, 0),
        (signed / "paired-development-v1-openrouter", cases, 1),
    ):
        requests = read(folder / "requests.json")
        if not offset:
            requests = requests["openrouter"]
        require(len(requests) == len(batch) + offset, "schedule size")
        for i, case in enumerate(batch, offset):
            req = requests[i]
            key = case["id"]
            row = read(folder / f"openrouter-{i}-settlement.json")
            require(
                row["ordinal"] == i and row["slot"] == key and key not in saved, "case identity"
            )
            require(
                req["model"] == row["model_version"] == MODEL
                and req["reasoning"]["enabled"] is False,
                "model drift",
            )
            require(
                row["request_sha256"] == pin(req)
                and json.loads(req["messages"][1]["content"])
                == {k: v for k, v in case.items() if k != "id"},
                "request mismatch",
            )
            actual = json.loads(
                read(folder / f"openrouter-{i}-response.json")["choices"][0]["message"]["content"]
            )
            require(row["answer"] == actual, "response mismatch")
            checks = evaluate(actual, case, refs[key])
            require(checks == row["checks"], "reference mismatch")
            saved[key] = {
                "input_pin": pin(case),
                "request_pin": pin(req),
                "answer_pin": pin(actual),
                "literal": checks["literal_evidence"],
                **{
                    k: actual[k] for k in ("action", "missing_fields", "total_minor", "delta_minor")
                },
            }
    return {
        "inputs": inputs + cases,
        "references": {k: {"family": families[k], **v} for k, v in refs.items()},
        "nemotron": saved,
    }


if __name__ == "__main__":
    for kind, artifact in rebuild(Path(sys.argv[1])).items():
        path = DATA / f"revenue-benchmark-{kind}-v1.json"
        if path.exists():
            require(read(path) == artifact, f"archived {kind} mismatch")
            print(f"Verified {kind}")
            continue
        with path.open("x", encoding="utf8", newline="\n") as f:
            json.dump(artifact, f, indent=2, ensure_ascii=False)
            f.write("\n")
