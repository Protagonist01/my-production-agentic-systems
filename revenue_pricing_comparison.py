"""Compare fixed v1 replay and dated pricing, then grade fresh X12 predictions separately."""

import json
from typing import Any

from revenue_benchmark import DATA, Row, decision, evaluate, hybrid, pin, rules, run, summarize
from revenue_pricing import dated_rules
from revenue_terms import Terms, reconcile


def load(name: str) -> Any:
    return json.loads((DATA / f"revenue-{name}-v1.json").read_bytes())


def score(kind: str, records: Row, *, partial: bool, legacy: bool = False) -> Row:
    refs = load(kind + "-references")
    rows: dict[str, Row] = {k: {} for k in ("rules", "model", "hybrid")}
    for case in load(kind + "-inputs"):
        key = case["id"]
        direct = dated_rules(case["schedule"], case["order"], partial=partial)
        if legacy:
            direct = rules(case["schedule"], case["order"])
        if kind == "benchmark":
            model = records[key]
            combined = hybrid(direct, model, case["order"])
        else:
            model = records.get(key, {}).get("answer")
            combined = direct
            if model is not None and direct is None:
                if legacy:
                    quotes = model["evidence"]
                    literal = bool(quotes) and all(
                        len(q.strip()) >= 3 and (q in case["order"] or q in case["schedule"])
                        for q in quotes
                    )
                    combined = hybrid(None, dict(model, literal=literal), case["order"])
                else:
                    combined = reconcile(case, Terms.model_validate(model))
        for name, pred in (
            ("rules", direct or decision("review")),
            ("model", model),
            ("hybrid", combined),
        ):
            rows[name][key] = evaluate(refs[key], pred)
    scores = {}
    for arm, results in rows.items():
        report = summarize(results, refs)
        report["amount_weighted_exact_recall"] = (
            report["exact_discrepancy_minor"] / report["discrepancy_minor"]
        )
        scores[arm] = report
    return scores


def comparison(records: Row) -> Row:
    if pin(records) != "de1cda317347043d1f3230bcf81580f0c3a2495a0747c59c9e3adba8baf12d9e":
        raise ValueError("X12 observations changed")
    original = run()
    saved = load("benchmark-nemotron")
    return dict(
        release_allowed=False,
        manifest=original["manifest"],
        baseline=original["replay"]["scores"],
        dates=score("benchmark", saved, partial=False),
        dates_and_proration=score("benchmark", saved, partial=True),
        challenge_legacy=score("challenge", records, partial=False, legacy=True),
        challenge=score("challenge", records, partial=True),
        attempted=len(records),
        failures=[k for k, v in records.items() if "answer" not in v],
    )


if __name__ == "__main__":
    path = DATA / "revenue-x12-observations-v1.json"
    print(json.dumps(comparison(json.loads(path.read_bytes())), indent=2))
