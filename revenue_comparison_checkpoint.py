"""Offline comparison checkpoint. No credentials, provider access or billing effects."""

import json
from collections.abc import Callable
from pathlib import Path

import revenue_formula_study as formulas
import revenue_rates_study as rates
import revenue_value_study as value
from revenue_benchmark import DATA, Row, pin


def replay(
    name: str,
    records: Row,
    saved: Row,
    cases: list[Row],
    calls: list[Row],
    scorer: Callable[[Row], Row],
) -> Row:
    ids = [c["id"] for c in cases]
    if len(ids) != 12 or len(set(ids)) != 12 or set(records) - set(ids):
        raise ValueError(f"{name} inventory")
    remaining = []
    failed = []
    for key, wire in zip(ids, calls, strict=True):
        if key not in records:
            remaining.append(key)
            continue
        r = records[key]
        if r.get("request_pin") != pin(wire):
            raise ValueError(f"{name} request mismatch")
        if "answer" not in r:
            if not r.get("failure") or r["failure"] == "unsettled":
                raise ValueError(f"{name} unresolved receipt")
            failed.append(key)
        elif r.get("failure") or r.get("http") != 200 or r.get("cost") != 0 or not r["answer"]:
            raise ValueError(f"{name} inconsistent receipt")
    computed = scorer(records)
    if computed != saved:
        raise ValueError(f"{name} score changed")
    return dict(
        attempts=len(records),
        answers=len(records) - len(failed),
        failed=failed,
        remaining=remaining,
        receipt_digest=pin(records),
        scores=computed["scores"],
    )


def checkpoint(root: Path = DATA) -> Row:
    reports = {}
    for name, study, cases in (
        ("rates", rates, rates.load("inputs")),
        ("value", value, value.load("inputs")),
        ("formula", formulas, value.load("inputs")),
    ):
        calls = study.plan()
        if name == "rates":
            slots = max(
                (
                    n
                    for n in range(6, 13)
                    if (root / f"revenue-rates-observations-{n}-v6.json").is_file()
                ),
                default=0,
            )
            suffix = f"{slots}-v6"
        else:
            suffix = "v8" if name == "value" else "v9"
        obs = root / f"revenue-{name}-observations-{suffix}.json"
        result = root / f"revenue-{name}-results-{suffix}.json"
        if obs.exists() != result.exists():
            raise ValueError(f"{name} incomplete export")
        if not obs.exists():
            reports[name] = dict(
                attempts=0, answers=0, failed=[], remaining=[c["id"] for c in cases]
            )
            continue
        records = json.loads(obs.read_bytes())
        if name == "rates":
            original = rates.load("observations-6")
            if len(records) != slots or any(records.get(k) != v for k, v in original.items()):
                raise ValueError("changed rates history")
        reports[name] = replay(
            name, records, json.loads(result.read_bytes()), cases, calls, study.score
        )
    return dict(
        studies=reports,
        all_slots_accounted=all(not r["remaining"] for r in reports.values()),
        release_allowed=False,
    )


if __name__ == "__main__":
    print(json.dumps(checkpoint(), indent=2))
