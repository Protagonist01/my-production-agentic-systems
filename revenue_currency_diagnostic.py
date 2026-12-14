"""Post-study diagnostic for one explicit USD monthly fee. No provider dispatch."""

import json
import re
from typing import Any

from revenue_authority import assess
from revenue_authority_score import report
from revenue_benchmark import DATA, Row, cents, decision, evaluate, invoice, summarize
from revenue_prospective import checked
from revenue_terms import Terms

USD = re.compile(
    r"(?<![A-Za-z])(?:US)?\$\s*((?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]{2})?)"
    r"(?![\w]|[.,][0-9])"
)


def monthly(case: Row, answer: Row) -> Row:
    """Retain literal citation checks. No implicit choice between multiple prices."""
    schedule, order = case["schedule"], case["order"]
    claims = Terms.model_validate(answer)
    review = decision("review")
    issued = invoice(order)
    prices = USD.findall(schedule)
    if (
        len(prices) != 1
        or schedule.count("$") != 1
        or "USD " in schedule
        or issued is None
        or claims.action != "analyze"
        or claims.basis != "flat"
        or claims.quantity != 1
        or claims.credit_minor != 0
        or claims.missing_fields
    ):
        return review
    fee = cents(prices[0])
    if claims.unit_price_minor != fee or not all(
        len(q.strip()) >= 3 and (q in schedule or q in order) for q in claims.evidence
    ):
        return review
    if not any(
        q in schedule and "monthly fee" in q.lower() and USD.findall(q) == prices
        for q in claims.evidence
    ):
        return review
    return decision("analyze", total=fee, delta=fee - issued)


def diagnostic() -> dict[str, Any]:
    records = json.loads((DATA / "revenue-prospective-observations-v3.json").read_bytes())
    original = json.loads((DATA / "revenue-prospective-results-v3.json").read_bytes())
    if report(records) != original:
        raise ValueError("frozen result mismatch")
    refs = checked("references")
    rows = {}
    for case in checked("inputs"):
        key = case["id"]
        answer = records[key]["answer"]
        prior = assess(case, answer)[1]
        pred = monthly(case, answer) if prior == decision("review") else prior
        rows[key] = evaluate(refs[key], pred)
    return summarize(rows, refs)


if __name__ == "__main__":
    print(json.dumps(diagnostic(), indent=2))
