"""Post-study probe. Keep the v4 candidate and all financial outputs immutable."""

import json
import re

from revenue_benchmark import DATA, Row, decision, evaluate, invoice, summarize
from revenue_commercial import Facts, amounts, assess, locate
from revenue_commercial_run import checked
from revenue_commercial_score import score
from revenue_terms import Terms


def retainer(case: Row, raw: Row) -> Row | None:
    schedule, order = case["schedule"], case["order"]
    if not re.search(r"\bmonthly retainer\b", schedule, re.I):
        return assess(case, raw)[1]
    facts = Facts(**case["facts"])
    claims = Terms.model_validate(raw)
    review = decision("review")
    # Do not strip words from evidence. Bind one explicit monthly minimum
    # and verify the hours before accepting any flat fee.
    clause = re.fullmatch(
        r"(?:Consultant will provide )?(?:agreed upon )?services for at least "
        r"([0-9]+) hours per month for a monthly retainer of (?:US)?\$[0-9,.]+",
        schedule,
        re.I,
    )
    usage = re.findall(r"\bExactly ([0-9]+) verified hours were provided\.", order, re.I)
    if not clause or len(usage) != 1 or int(usage[0]) < int(clause[1]):
        return review
    prices = amounts(schedule)
    issued = invoice(order)
    if (
        facts.event != "absent"
        or facts.basis != "flat"
        or facts.quantity != 1
        or issued is None
        or issued != facts.issued
        or len(prices) != 1
        or claims.action != "analyze"
        or claims.missing_fields
        or claims.basis != "flat"
        or claims.unit_price_minor != prices[0]
        or claims.quantity != 1
        or claims.credit_minor != 0
    ):
        return review
    support = False
    for quote in claims.evidence:
        span = locate(schedule, quote)
        if span and span.original == schedule:
            support = True
        elif not span and not locate(order, quote):
            return review
    return decision("analyze", total=prices[0], delta=prices[0] - issued) if support else review


def replay() -> Row:
    records = json.loads((DATA / "revenue-commercial-observations-v4.json").read_bytes())
    if score(records) != json.loads((DATA / "revenue-commercial-results-v4.json").read_bytes()):
        raise ValueError("Original score differs")
    refs = checked("references")
    results = {}
    for case in checked("inputs"):
        key = case["id"]
        results[key] = evaluate(refs[key], retainer(case, records[key]["answer"]))
    return summarize(results, refs)


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2))
