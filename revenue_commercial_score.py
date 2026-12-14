"""Score all scheduled cases, including provider failures and abstentions."""

import json

from revenue_authority import assess as prior
from revenue_benchmark import DATA, Row, evaluate, invoice, pin, summarize
from revenue_commercial import assess
from revenue_commercial_run import checked, plan


def score(records: Row) -> Row:
    refs = checked("references")
    inputs = checked("inputs")
    urls = checked("sources")
    keys = {c["id"] for c in inputs}
    if keys != set(refs) or len(keys) != 12 or set(records) - keys:
        raise ValueError("invalid inventory")
    arms: dict[str, Row] = {name: {} for name in ("rules", "model", "prior", "hybrid")}
    for c, payload in zip(inputs, plan(), strict=True):
        key = c["id"]
        ref = refs[key]
        record = records.get(key, {})
        raw = record.get("answer")
        if key in records and record.get("request_pin") != pin(payload):
            raise ValueError("wrong input")
        if raw is not None and (record.get("cost") != 0 or record.get("http") != 200):
            raise ValueError("invalid observation")
        if (
            ref["family"] not in urls
            or invoice(c["order"]) != c["facts"]["issued"]
            or ref["expected_total_minor"] - ref["expected_delta_minor"] != c["facts"]["issued"]
        ):
            raise ValueError("invalid reference")
        direct, combined = assess(c, raw)
        for name, pred in (
            ("rules", direct),
            ("model", raw),
            ("prior", prior(c, raw)[1]),
            ("hybrid", combined),
        ):
            arms[name][key] = evaluate(ref, pred)
    result = {}
    for name, rows in arms.items():
        metrics = summarize(rows, refs)
        metrics.update(
            amount_weighted_exact_recall=metrics["exact_discrepancy_minor"]
            / metrics["discrepancy_minor"],
            incorrect_financial_outputs=[k for k, r in rows.items() if r.get("unsafe")],
            deferred=[k for k, r in rows.items() if r["observed"] and r.get("action") != "analyze"],
            unresolved=[k for k, r in rows.items() if not r["observed"]],
            correct_controls=sum(
                r["correct"] for k, r in rows.items() if refs[k]["expected_delta_minor"] == 0
            ),
            false_flags=[
                k
                for k, r in rows.items()
                if r.get("unsafe") and refs[k]["expected_delta_minor"] == 0
            ],
        )
        result[name] = metrics
    return dict(
        attempts=len(records), release_allowed=False, observations_pin=pin(records), scores=result
    )


if __name__ == "__main__":
    print(
        json.dumps(
            score(json.loads((DATA / "revenue-commercial-observations-v4.json").read_bytes())),
            indent=2,
        )
    )
