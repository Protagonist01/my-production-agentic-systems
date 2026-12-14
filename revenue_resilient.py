"""Read-only v7 candidate for single-line USD fees with trusted packet metadata."""

import re
from typing import Literal

from pydantic import ValidationError

from revenue_benchmark import Row, decision
from revenue_commercial import amounts, locate
from revenue_obligations import Packet, resolve
from revenue_rate_check import inspect_verified, words
from revenue_terms import Terms

# Match the complete fee statement. Never strip an unknown qualifier or an
# arbitrary parenthesis to turn a conditional rate into an unconditional one.
FEE = re.compile(
    r"(?:(?:the )?(?:company shall pay |consultant shall receive |consultant shall be paid )?"
    r"(?:(?:a |the )?(?:consulting |cash |service )?(?:fee|rate)"
    r"(?: of| in the amount of|:)? |at (?:a |the )?rate of )?)"
    r"(?:(?P<written>[a-z -]{1,110}) (?:u\.s\. )?dollars? \((?P<pair>(?:US)?\$ *[\d,.]+)\)"
    r"|(?P<plain>(?:US\$|USD *\$?|\$) *[\d,.]+))"
    r'(?: \("(?:the )?(?:cash compensation|consulting fee|service fee|hourly rate|fee)"\))?'
    r"(?: per |/)(?P<unit>hour|month|seat)"
    r"(?P<tail> worked| for services (?:performed|rendered)"
    r"| for each hour devoted to consulting)?\.?",
    re.I | re.ASCII,
)


def strict_rate(text: str, unit: str) -> int | None:
    text = " ".join(text.split())
    match = FEE.fullmatch(text)
    if not match or match["unit"].lower() != unit:
        return None
    if unit != "hour" and (match["tail"] or "hourly rate" in text.lower()):
        return None
    token = match["pair"] or match["plain"]
    prices = amounts(token)
    if len(prices) != 1 or prices[0] <= 0 or not token[-1].isdigit():
        return None
    rate = prices[0]
    if match["written"]:
        if rate % 100 or rate >= 100_000_000:
            return None
        written = match["written"].lower()
        if not re.fullmatch(r"[a-z]+(?:[ -][a-z]+)*", written):
            return None
        canonical = words(rate // 100)
        forms = {canonical, canonical.replace("hundred ", "hundred and ")}
        if written.replace("-", " ") not in forms:
            return None
    return rate


Failure = Literal["timeout", "throttled", "unavailable"]


def assess(p: Packet, answer: Row | None, *, outage: Failure | None = None) -> tuple[Row, str]:
    """Only a classified availability failure enables the restricted local path."""
    review = decision("review")
    doc, _ = resolve(p)
    if doc is None:
        direct, _, why = inspect_verified(p, None)
        return direct, why
    assert doc.excerpt and p.quantity
    rate = strict_rate(doc.excerpt, p.unit)
    if rate is None:
        return review, "unsupported_clause"
    total = rate * p.quantity
    delta = total - p.issued_minor
    result = decision("analyze", total=total, delta=delta)
    if answer is None:
        if outage in ("timeout", "throttled", "unavailable"):
            return result, "local_" + str(outage)
        return review, "unverified_failure"
    if outage is not None:
        return review, "contradictory_status"
    try:
        c = Terms.model_validate(answer)
    except ValidationError:
        return review, "invalid_response"
    if (
        c.action != "analyze"
        or c.missing_fields
        or c.credit_minor != 0
        or c.quantity != p.quantity
        or c.unit_price_minor != rate
        or c.total_minor != total
        or c.delta_minor != delta
    ):
        return review, "claim_disagrees"
    if (
        len(c.evidence) != 1
        or not (span := locate(doc.excerpt, c.evidence[0]))
        or span.original.strip() != doc.excerpt.strip()
    ):
        return review, "unsupported_citation"
    if c.basis != ("flat" if p.unit == "month" else "per_unit"):
        if p.unit == "hour" and p.quantity > 1 and c.basis == "flat":
            return result, "corrected_hourly_basis"
        return review, "basis_disagrees"
    return result, "verified"


def classify(receipt: Row) -> Failure | None:
    if receipt.get("answer") is not None:
        return None
    if receipt.get("failure") == "http":
        if receipt.get("http") == 429:
            return "throttled"
        if receipt.get("http") in (502, 503, 504):
            return "unavailable"
    if receipt.get("failure") in ("ReadTimeout", "ConnectTimeout") and "http" not in receipt:
        return "timeout"
    return None
