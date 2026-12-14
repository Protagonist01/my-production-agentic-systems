"""Measure model wins, losses and correctly cited reviewer leads separately."""

import json

from revenue_benchmark import DATA, Row, evaluate, summarize
from revenue_commercial import locate
from revenue_extensions import verify
from revenue_obligations import Packet, resolve
from revenue_rate_check import inspect_verified
from revenue_resilient import classify


def compare(cases: list[Row], refs: Row, receipts: Row) -> Row:
    if (
        len(cases) != len(refs)
        or {c["id"] for c in cases} != set(refs)
        or receipts.keys() - refs.keys()
    ):
        raise ValueError("inventory")
    rows: dict[str, Row] = {a: {} for a in ("rules", "broader_rules", "model", "hybrid")}
    reasons = {}
    leads = []
    for case in cases:
        k = case["id"]
        p = Packet.model_validate(case["packet"])
        r = receipts.get(k, {})
        answer = r.get("answer")
        ref = refs[k]
        if (
            ref["expected_action"] == "analyze"
            and ref["expected_total_minor"] - ref["expected_delta_minor"] != p.issued_minor
        ):
            raise ValueError("reference arithmetic")
        rules, _ = verify(p, None, outage="unavailable")
        hybrid, reasons[k] = verify(p, answer, outage=classify(r))
        for arm, pred in (
            ("rules", rules),
            ("broader_rules", inspect_verified(p, None)[0]),
            ("model", answer),
            ("hybrid", hybrid),
        ):
            rows[arm][k] = evaluate(ref, pred)
        doc, _ = resolve(p)
        # Evaluator-only diagnostic. A correct raw amount alone is insufficient.
        if (
            answer
            and not rows["rules"][k]["correct"]
            and rows["model"][k]["correct"]
            and answer["action"] == "analyze"
            and doc
            and doc.excerpt
            and p.quantity
            and len(answer["evidence"]) == 1
            and (span := locate(doc.excerpt, answer["evidence"][0]))
            and span.original.strip() == doc.excerpt.strip()
            and answer["basis"] == ("flat" if p.unit == "month" else "per_unit")
            and answer["quantity"] == p.quantity
            and answer["credit_minor"] == 0
            and type(answer["unit_price_minor"]) is int
            and (
                answer["unit_price_minor"] == ref["expected_rate_minor"]
                if "expected_rate_minor" in ref
                else answer["unit_price_minor"] * p.quantity == answer["total_minor"]
            )
        ):
            leads.append(k)
    scores = {}
    for arm, results in rows.items():
        s = summarize(results, refs)
        s["wrong_outputs"] = [k for k, v in results.items() if v.get("unsafe")]
        s["outputs"] = [k for k, v in results.items() if v.get("action") == "analyze"]
        s["clean_correct"] = [
            k for k, v in results.items() if refs[k]["expected_delta_minor"] == 0 and v["correct"]
        ]
        s["recall"] = s["exact_discrepancy_minor"] / s["discrepancy_minor"]
        s["wins_vs_rules"] = [
            k for k, v in results.items() if v["correct"] and not rows["rules"][k]["correct"]
        ]
        s["losses_vs_rules"] = [
            k for k, v in results.items() if not v["correct"] and rows["rules"][k]["correct"]
        ]
        scores[arm] = s
    return dict(
        scores=scores,
        verified_review_leads=leads,
        correct_beyond_both=[k for k in leads if not rows["broader_rules"][k]["correct"]],
        hybrid_reasons=reasons,
        release_allowed=False,
    )


def historical() -> Row:
    from revenue_obligations_run import checked
    from revenue_obligations_score import score
    from revenue_outage_score import data, run
    from revenue_rates_study import load

    run()
    saved = json.loads((DATA / "revenue-obligations-observations-v5.json").read_bytes())
    if score(saved) != json.loads((DATA / "revenue-obligations-results-v5.json").read_bytes()):
        raise ValueError("changed prior study")
    records = load("observations-6")
    return dict(
        v5=compare(checked("inputs"), checked("references"), saved),
        v6_answered=compare(
            [c for c in load("inputs") if "answer" in records.get(c["id"], {})],
            {k: v for k, v in load("references").items() if "answer" in records.get(k, {})},
            {k: r for k, r in records.items() if "answer" in r},
        ),
        v7_outage=compare(
            data("inputs"),
            data("references"),
            {c["id"]: {"failure": "ReadTimeout"} for c in data("inputs")},
        ),
    )


if __name__ == "__main__":
    print(json.dumps(historical(), indent=2))
