"""Independent price and unit verification on resolved single-line USD obligations."""

import re

from revenue_benchmark import Row, decision
from revenue_commercial import FOREIGN, amounts, locate
from revenue_obligations import Packet, inspect_line, resolve
from revenue_terms import Terms

SMALL = (
    "zero one two three four five six seven eight nine ten eleven "
    "twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen"
).split()
TENS = "zero ten twenty thirty forty fifty sixty seventy eighty ninety".split()


def words(n: int) -> str:
    if n < 20:
        return SMALL[n]
    if n < 100:
        first, rest = TENS[n // 10], n % 10
    else:
        scale, label = (100, "hundred") if n < 1000 else (1000, "thousand")
        first, rest = words(n // scale) + " " + label, n % scale
    return first + (" " + words(rest) if rest else "")


PAIR = re.compile(r"\bdollars?\s*\(\s*(\$\s*[\d,.]+)\s*\)", re.I)
UNITS = {
    "hour": r"\bhourly\b",
    "month": r"\bmonthly\b",
    "seat": r"\bper[- ]seat\b",
}


def verified_rate(text: str, unit: str) -> int | None:
    if re.search(r"(?<![a-z])[-\u2212]\s*[a-z]", text, re.I):
        return None
    if FOREIGN.search(text) or re.search(
        r"\b(?:less|minus|negative|credit|discount|except|or|plus|minimum|maximum|"
        r"cap|up to|not|if|unless|subject to|upon|after|per annum|annual|"
        r"yearly|daily|weekly|flat rate|one.time)\b|[%+]",
        text,
        re.I,
    ):
        return None
    pair = PAIR.search(text)
    if pair:
        numeric = amounts(pair[1])
        if len(numeric) != 1 or numeric[0] % 100 or not 0 < numeric[0] < 100_000_000:
            return None
        prefix = text[: pair.start()].lower().replace("-", " ").split()
        expected = words(numeric[0] // 100).split()
        # Only a complete written number following a known boundary is supported.
        if prefix[-len(expected) :] != expected or (
            len(prefix) > len(expected)
            and prefix[-len(expected) - 1] not in {"of", "is", "pay", "paid", "at", "fee:", "rate:"}
        ):
            return None
        text = text[: pair.start()] + pair[1] + text[pair.end() :]
    if re.search(r"\bdollars?\b|[()]", text, re.I):
        return None
    rates = amounts(text)
    if len(rates) != 1 or rates[0] <= 0:
        return None
    units = {u for u, pattern in UNITS.items() if re.search(pattern, text, re.I)}
    units.update(
        re.findall(
            r"(?:\bper\s+|\ba\s+|\beach\s+(?:calendar\s+)?|/\s*)(hour|month|seat)\b", text.lower()
        )
    )
    if units != {unit} or re.search(
        r"\bper\s+(?!(?:month|hour|seat)\b)|\b(?:day|year|week|hours|months|seats)\b", text, re.I
    ):
        return None
    return rates[0]


def inspect_verified(p: Packet, model: Row | None) -> tuple[Row, Row | None, str]:
    doc, reason = resolve(p)
    if doc is None:
        scoped = {
            d.document: d
            for d in p.documents
            if d.signed
            and d.line == p.line
            and d.start <= p.period
            and (d.stop is None or p.period < d.stop)
        }
        direct, hybrid, _ = inspect_line(p, None)
        if reason == "unknown_trigger":
            missing = sorted(
                {
                    d.when.fact
                    for d in p.documents
                    if d.signed
                    and d.line == p.line
                    and d.start <= p.period
                    and (d.stop is None or p.period < d.stop)
                    and d.when
                    and d.when.fact not in p.observations
                }
            )
            reason += ":" + ",".join(missing)
        elif reason == "missing_parent":
            reason += ":" + ",".join(
                sorted(
                    {d.replaces for d in scoped.values() if d.replaces and d.replaces not in scoped}
                )
            )
        return direct, hybrid, reason
    assert doc.excerpt and p.quantity
    review = decision("review")
    rate = verified_rate(doc.excerpt, p.unit)
    if rate is None:
        return review, review, "unverified_rate_or_unit"
    total = rate * p.quantity
    direct = decision("analyze", total=total, delta=total - p.issued_minor)
    if model is None:
        return direct, None, "no_response"
    c = Terms.model_validate(model)
    if (
        c.action != "analyze"
        or c.missing_fields
        or c.credit_minor != 0
        or c.quantity != p.quantity
        or c.unit_price_minor != rate
    ):
        return direct, review, "claim_disagrees"
    if (
        len(c.evidence) != 1
        or not (span := locate(doc.excerpt, c.evidence[0]))
        or verified_rate(span.original, p.unit) != rate
    ):
        return direct, review, "unsupported_citation"
    if c.basis != ("flat" if p.unit == "month" else "per_unit"):
        # Recover only a mislabeled multi-hour rate with corroborating calculations.
        if (
            p.unit != "hour"
            or p.quantity <= 1
            or c.basis != "flat"
            or c.total_minor != total
            or c.delta_minor != total - p.issued_minor
            or span.original.strip() != doc.excerpt.strip()
        ):
            return direct, review, "basis_disagrees"
        return direct, direct, "corrected_hourly_basis"
    return direct, direct, reason
