"""Read-only USD fee evaluation. Order facts come from the evaluator's visible packet."""

import re
from dataclasses import dataclass
from typing import Literal

from revenue_benchmark import Row, decision, invoice
from revenue_terms import Terms, wire

# No inferred currencies, exchange rates, suffix multipliers or sub-cent rounding.
PRICE = re.compile(
    r"(?<![\w$+−-])(?:US\s*\$|USD\s*\$?|\$)\s*"
    r"((?:[1-9][0-9]{0,2}(?:,[0-9]{3})+|0|[1-9][0-9]*)(?:\.[0-9]{1,2})?)"
    r"(?![\w]|[.,][0-9]|\s*(?:million|billion|thousand|percent|%))",
    re.I,
)
FOREIGN = re.compile(r"\b(?:CAD|AUD|NZD|EUR|GBP|HKD|CNY|INR|Canadian|Australian)\b|[€£¥]", re.I)


def amounts(text: str) -> list[int]:
    if FOREIGN.search(text) or re.search(r"\(\s*(?:US[D$]|\$)|[-−+]\s*(?:USD|US\$|\$)", text):
        return []
    matches = list(PRICE.finditer(text))
    if len(matches) != len(re.findall(r"\bUSD\b(?:\s*\$)?|\$", text, re.I)):
        return []
    values = []
    for match in matches:
        whole, _, fraction = match[1].replace(",", "").partition(".")
        if len(whole) > 12:
            return []
        values.append(int(whole) * 100 + int(fraction.ljust(2, "0")))
    return values


@dataclass(frozen=True)
class Span:
    start: int
    end: int
    original: str


def locate(text: str, quote: str) -> Span | None:
    """Only whitespace runs may vary. Return unique original offsets, never rewritten text."""
    if not 3 <= len(quote.strip()) <= 1024:
        return None
    pattern = r"\s+".join(re.escape(token) for token in quote.split())
    hits = list(re.finditer(pattern, text))
    if len(hits) != 1:
        return None
    hit = hits[0]
    return Span(hit.start(), hit.end(), hit[0])


@dataclass(frozen=True)
class Facts:
    basis: Literal["flat", "per_unit"]
    quantity: int
    event: Literal["absent", "pending", "met", "unknown"]
    issued: int


def applicable(text: str, facts: Facts) -> int | None:
    rates = amounts(text)
    # An order explicitly reports whether the pricing event occurred. Never infer it
    # from the invoice, or assume that the second price in an arbitrary list wins.
    conditional = re.search(
        r"\b(?:if|unless|upon|provided|subject to|following|"
        r"after|adjusted|increase[ds]? to|thereafter)\b",
        text,
        re.I,
    )
    if facts.event == "absent":
        return rates[0] if len(rates) == 1 and not conditional else None
    if facts.event == "unknown" or len(rates) != 2:
        return None
    first, second = PRICE.finditer(text)
    transition = text[first.end() : second.start()]
    if not re.search(
        r"\b(?:adjusted|increase[sd]?|decrease[sd]?|reduced|changed|raised)\s+to\s*$",
        transition,
        re.I,
    ):
        return None
    if re.search(r"\b(?:not|unless|may|either|or)\b", transition, re.I):
        return None
    if not re.search(r"\b(?:upon|if|following|after)\b", text, re.I):
        return None
    return rates[int(facts.event == "met")]


def packet(case: Row, model: str) -> Row:
    payload = wire(case, model)
    payload["messages"][0]["content"] += (
        " All amounts are USD. A full monthly fee is flat with quantity 1. "
        "For hourly work quantity means billed hours. For an event-dependent change, use "
        "only an explicitly verified trigger. If missing, request conditions. "
        "Cite the full original pricing excerpt as a single exact quote and quote order facts "
        "separately. Do not introduce extra whitespace. Positive delta means underbilling."
    )
    return payload


def assess(case: Row, answer: Row | None) -> tuple[Row, Row | None]:
    """Closed line types. Model must agree on commercial fields before recomputation."""
    schedule = case["schedule"]
    facts = Facts(**case["facts"])
    review = decision("review")
    if facts.event not in ("absent", "pending", "met", "unknown") or facts.basis not in (
        "flat",
        "per_unit",
    ):
        return review, review
    if (
        invoice(case["order"]) != facts.issued
        or type(facts.quantity) is not int
        or facts.quantity < 1
    ):
        return review, review
    if facts.event == "unknown":
        missing = decision("request_information", ("conditions",))
        return missing, missing
    if facts.basis == "flat" and facts.quantity != 1:
        return review, review
    price = applicable(schedule, facts)
    if price is None:
        return review, review
    total = price * facts.quantity
    resolved = decision("analyze", total=total, delta=total - facts.issued)
    # Independent baseline accepts explicit adjacent rate/unit forms only.
    unit = (
        r"(?:per month|a month|monthly)" if facts.basis == "flat" else r"(?:per hour|an hour|/hr)"
    )
    direct = review
    if facts.event == "absent":
        rate = next(PRICE.finditer(schedule))
        if re.match(r"\s*" + unit + r"\b", schedule[rate.end() :], re.I):
            direct = resolved
    if answer is None:
        return direct, None
    claims = Terms.model_validate(answer)
    if (
        claims.action != "analyze"
        or claims.missing_fields
        or claims.basis != facts.basis
        or claims.quantity != facts.quantity
        or claims.credit_minor != 0
        or claims.unit_price_minor != price
    ):
        return direct, review
    cited = False
    for quote in claims.evidence:
        span = locate(schedule, quote)
        if span is None:
            if locate(case["order"], quote) is None:
                return direct, review
        elif amounts(span.original) == amounts(schedule):
            cited = True
    return direct, resolved if cited else review
