"""Paired comparison on the exact same provider responses for both verifiers."""

import hashlib
import json
from pathlib import Path
from typing import Any

from revenue_benchmark import DATA, Row, evaluate, pin, summarize
from revenue_demo_model import MODEL
from revenue_obligations import Packet, inspect_line, request
from revenue_rate_check import inspect_verified

FREEZE = "2bdaf4870bb70b1e5923c4c36664e705487fa3fa5b9407f15c15ccf7179f182b"


def load(name: str) -> Any:
    return json.loads((DATA / f"revenue-rates-{name}-v6.json").read_bytes())


def plan() -> list[Row]:
    freeze = load("freeze")
    if pin(freeze) != FREEZE:
        raise ValueError("changed freeze")
    for module, digest in freeze["files"].items():
        source = Path(__file__).with_name(module + ".py").read_text(encoding="utf8")
        if hashlib.sha256(source.encode()).hexdigest() != digest:
            raise ValueError("changed candidate")
    for field in ("inputs", "sources", "references"):
        if pin(load(field)) != freeze[field]:
            raise ValueError("changed data")
    payloads = [request(Packet.model_validate(c["packet"]), MODEL) for c in load("inputs")]
    if len(payloads) != 12 or pin(payloads) != freeze["requests"]:
        raise ValueError("changed requests")
    return payloads


def score(records: Row) -> Row:
    refs = load("references")
    cases = load("inputs")
    if len(refs) != 12 or set(refs) != {c["id"] for c in cases} or records.keys() - refs.keys():
        raise ValueError("invalid membership")
    rows: dict[str, Row] = {
        a: {} for a in ("prior_rules", "rules", "model", "prior_hybrid", "hybrid")
    }
    reasons = {}
    basis_errors = []
    for c, payload in zip(cases, plan(), strict=True):
        k = c["id"]
        rec = records.get(k, {})
        if k in records and rec.get("request_pin") != pin(payload):
            raise ValueError("wrong request")
        m = rec.get("answer")
        if m is not None and (rec.get("http") != 200 or rec.get("cost") != 0):
            raise ValueError("unverified answer")
        p = Packet.model_validate(c["packet"])
        ref = refs[k]
        if (
            ref["expected_action"] == "analyze"
            and ref["expected_total_minor"] - p.issued_minor != ref["expected_delta_minor"]
        ):
            raise ValueError("reference arithmetic")
        old, prior, _ = inspect_line(p, m)
        new, combined, reasons[k] = inspect_verified(p, m)
        if (
            m
            and m["action"] == "analyze"
            and m["basis"] != ("flat" if p.unit == "month" else "per_unit")
        ):
            basis_errors.append(k)
        for arm, pred in zip(rows, (old, new, m, prior, combined), strict=True):
            rows[arm][k] = evaluate(ref, pred)
    scores = {}
    for arm, results in rows.items():
        s = summarize(results, refs)
        s["amount_weighted_exact_recall"] = s["exact_discrepancy_minor"] / s["discrepancy_minor"]
        s["wrong_financial_outputs"] = [k for k, v in results.items() if v.get("unsafe")]
        s["correct_clean_invoices"] = [
            k for k, v in results.items() if refs[k]["expected_delta_minor"] == 0 and v["correct"]
        ]
        scores[arm] = s
    return dict(
        release_allowed=False,
        records_pin=pin(records),
        attempts=len(records),
        scores=scores,
        hybrid_reasons=reasons,
        model_basis_errors=basis_errors,
    )


if __name__ == "__main__":
    print(json.dumps(score(load("observations")), indent=2))
