"""Score withheld and resolved lines separately, without accessing provider credentials."""

import json

from revenue_benchmark import DATA, Row, evaluate, pin, summarize
from revenue_obligations import Packet, inspect_line
from revenue_obligations_run import checked, plan


def score(records: Row) -> Row:
    cases = checked("inputs")
    refs = checked("references")
    sources = checked("sources")
    keys = {c["id"] for c in cases}
    if keys != set(refs) or len(keys) != 12 or set(records) - keys:
        raise ValueError("bad membership")
    rows: dict[str, Row] = {arm: {} for arm in ("rules", "model", "hybrid")}
    reasons = {}
    for case, payload in zip(cases, plan(), strict=True):
        key = case["id"]
        record = records.get(key, {})
        if key in records and record.get("request_pin") != pin(payload):
            raise ValueError("input mismatch")
        answer = record.get("answer")
        if answer is not None and (record.get("http") != 200 or record.get("cost") != 0):
            raise ValueError("unverified completion")
        p = Packet.model_validate(case["packet"])
        ref = refs[key]
        if ref["family"] not in sources:
            raise ValueError("unknown source")
        if ref["expected_action"] == "analyze":
            if ref["expected_total_minor"] - p.issued_minor != ref["expected_delta_minor"]:
                raise ValueError("reference arithmetic")
        elif ref["expected_total_minor"] is not None or ref["expected_delta_minor"] is not None:
            raise ValueError("unresolved amount")
        direct, combined, reason = inspect_line(p, answer)
        reasons[key] = reason
        for arm, pred in (("rules", direct), ("model", answer), ("hybrid", combined)):
            rows[arm][key] = evaluate(ref, pred)
    scores = {}
    for arm, results in rows.items():
        summary = summarize(results, refs)
        summary["amount_weighted_exact_recall"] = (
            summary["exact_discrepancy_minor"] / summary["discrepancy_minor"]
        )
        summary["wrong_financial_outputs"] = [k for k, r in results.items() if r.get("unsafe")]
        summary["unnecessary_reviews"] = [
            k
            for k, r in results.items()
            if refs[k]["expected_action"] == "analyze"
            and r.get("action") in ("review", "request_information")
        ]
        summary["unobserved"] = [k for k, r in results.items() if not r["observed"]]
        scores[arm] = summary
    return dict(
        release_allowed=False,
        records_pin=pin(records),
        attempts=len(records),
        scores=scores,
        hybrid_reasons=reasons,
    )


if __name__ == "__main__":
    print(
        json.dumps(
            score(json.loads((DATA / "revenue-obligations-observations-v5.json").read_bytes())),
            indent=2,
        )
    )
