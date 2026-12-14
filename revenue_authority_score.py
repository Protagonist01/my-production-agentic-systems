"""Separate the exposed X12 regression from the new agreement-family evaluation."""

import json

from revenue_authority import assess
from revenue_benchmark import DATA, Row, evaluate, invoice, pin, summarize
from revenue_pricing_comparison import comparison, load
from revenue_prospective import checked, plan


def score(cases: list[Row], references: Row, records: Row, stage: int) -> Row:
    ids = {c["id"] for c in cases}
    if ids != set(references) or len(ids) != len(cases) or set(records) - ids:
        raise ValueError("schedule mismatch")
    arms: dict[str, Row] = {"rules": {}, "model": {}, "hybrid": {}}
    for case in cases:
        key = case["id"]
        raw = records.get(key, {}).get("answer")
        rules, hybrid = assess(case, raw, stage)
        for name, pred in (("rules", rules), ("model", raw), ("hybrid", hybrid)):
            arms[name][key] = evaluate(references[key], pred)
    result = {}
    for name, rows in arms.items():
        stats = summarize(rows, references)
        stats["amount_weighted_exact_recall"] = (
            stats["exact_discrepancy_minor"] / stats["discrepancy_minor"]
        )
        stats["wrong_amount_ids"] = [k for k, r in rows.items() if r.get("unsafe")]
        stats["correct_controls"] = sum(
            rows[k]["correct"] for k, r in references.items() if r["expected_delta_minor"] == 0
        )
        stats["absolute_missed_minor"] = (
            stats["discrepancy_minor"] - stats["exact_discrepancy_minor"]
        )
        result[name] = stats
    return result


def report(records: Row) -> Row:
    original = load("x12-observations")
    comparison(original)
    stages = [
        score(load("challenge-inputs"), load("challenge-references"), original, i) for i in range(5)
    ]
    inputs = checked("inputs")
    refs = checked("references")
    for case, payload in zip(inputs, plan(), strict=True):
        key = case["id"]
        if key in records and records[key]["request_pin"] != pin(payload):
            raise ValueError("wrong request")
        ref = refs[key]
        issued = invoice(case["order"])
        if issued is None or issued + ref["expected_delta_minor"] != ref["expected_total_minor"]:
            raise ValueError("invalid reference")
    return dict(
        release_allowed=False,
        observations_pin=pin(records),
        attempts=len(records),
        challenge_stages=stages,
        prior_logic=score(inputs, refs, records, 0),
        frozen=score(inputs, refs, records, 4),
    )


if __name__ == "__main__":
    observations = json.loads((DATA / "revenue-prospective-observations-v3.json").read_bytes())
    print(json.dumps(report(observations), indent=2))
