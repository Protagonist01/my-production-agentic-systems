"""Paired outage simulation and saved receipt replay. No provider access."""

import hashlib
import json
from pathlib import Path
from typing import Any

from revenue_benchmark import DATA, Row, evaluate, pin, summarize
from revenue_obligations import Packet
from revenue_rate_check import inspect_verified
from revenue_rates_study import load, score
from revenue_resilient import assess, classify

FREEZE = "17cd6401237bd3cf9d1ecb86734928b5977b2404e863f3a3bac153036ddd0987"


def data(name: str) -> Any:
    return json.loads((DATA / f"revenue-outage-{name}-v7.json").read_bytes())


def compare(cases: list[Row], refs: Row, records: Row | None = None) -> Row:
    keys = [c["id"] for c in cases]
    if len(keys) != len(refs) or set(keys) != set(refs):
        raise ValueError("membership changed")
    rows: dict[str, Row] = {a: {} for a in ("rules_v6", "hybrid_v6", "hybrid_v7")}
    reasons = {}
    for case in cases:
        k = case["id"]
        p = Packet.model_validate(case["packet"])
        ref = refs[k]
        if (
            ref["expected_action"] == "analyze"
            and ref["expected_total_minor"] - p.issued_minor != ref["expected_delta_minor"]
        ):
            raise ValueError("bad reference arithmetic")
        receipt: Row = records.get(k, {}) if records is not None else {"failure": "ReadTimeout"}
        model = receipt.get("answer")
        rules, old, _ = inspect_verified(p, model)
        new, reasons[k] = assess(p, model, outage=classify(receipt))
        for arm, pred in (("rules_v6", rules), ("hybrid_v6", old), ("hybrid_v7", new)):
            rows[arm][k] = evaluate(ref, pred)
    report = {}
    for arm, results in rows.items():
        s = summarize(results, refs)
        s["recall"] = s["exact_discrepancy_minor"] / s["discrepancy_minor"]
        s["clean_resolved"] = [
            k for k, v in results.items() if refs[k]["expected_delta_minor"] == 0 and v["correct"]
        ]
        s["financial_outputs"] = [k for k, v in results.items() if v.get("action") == "analyze"]
        s["incorrect_outputs"] = [k for k, v in results.items() if v.get("unsafe")]
        report[arm] = s
    return {"arms": report, "routing": reasons}


def run(checkpoint: int = 6) -> Row:
    freeze = data("freeze")
    if pin(freeze) != FREEZE:
        raise ValueError("protocol changed")
    for key, digest in freeze["data"].items():
        if pin(data(key)) != digest:
            raise ValueError("data changed")
    raw = Path(__file__).with_name("revenue_resilient.py").read_text(encoding="utf8")
    if hashlib.sha256(raw.encode()).hexdigest() != freeze["candidate"]:
        raise ValueError("candidate changed")
    records = load(f"observations-{checkpoint}")
    if len(records) != checkpoint or score(records) != load(f"results-{checkpoint}"):
        raise ValueError("wrong checkpoint")
    return dict(
        release_allowed=False,
        attempts=checkpoint,
        records_pin=pin(records),
        replay=compare(load("inputs"), load("references"), records),
        development_outage=compare(load("inputs"), load("references")),
        fresh_outage=compare(data("inputs"), data("references")),
    )


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
