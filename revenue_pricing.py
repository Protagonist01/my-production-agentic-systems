"""Read-only pricing candidate for explicit dated USD lines. No inferred proration."""

import calendar
import re
from dataclasses import dataclass

from revenue_benchmark import Row, cents, decision, rules

MONTH = "(?:" + "|".join(calendar.month_name[1:]) + ")"
YEAR = r"[1-9][0-9]{3}"
PERIOD = rf"{MONTH} {YEAR} through {MONTH} {YEAR}"
DOLLARS = r"USD ((?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)\.[0-9]{2})"
SHORT = rf"{MONTH}(?:-|–| through ){MONTH} {YEAR}"


def month(name: str, year: str) -> int:
    return int(year) * 12 + list(calendar.month_name).index(name)


def interval(text: str) -> tuple[int, int]:
    """Convert inclusive month names to a half-open range."""
    parts = re.split(r" through |–|-| ", text)
    if len(parts) == 3:
        start, end, year = parts
        return month(start, year), month(end, year) + 1
    start, y1, end, y2 = parts
    return month(start, y1), month(end, y2) + 1


@dataclass(frozen=True)
class Rate:
    period: tuple[int, int]
    price_minor: int
    evidence: str


def select(rates: list[Rate], requested: tuple[int, int]) -> Rate | None:
    start, end = requested
    if start >= end or any(a >= b for a, b in (r.period for r in rates)):
        return None
    applicable = [r for r in rates if r.period[0] < end and r.period[1] > start]
    if len(applicable) != 1 or applicable[0].period != requested:
        return None
    return applicable[0]


def annual(schedule: str, order: str) -> Row:
    header = re.fullmatch(
        r"The signed order prices ([\w -]+) at (.+)\. Both are annual charges\.", schedule
    )
    bill = re.fullmatch(
        rf"The service is ([\w -]+) from ({PERIOD})\. The annual invoice is {DOLLARS}\.", order
    )
    if not header or not bill or header[1] != bill[1]:
        return decision("review")
    rates = []
    for line in header[2].split(" and "):
        match = re.fullmatch(rf"{DOLLARS} for ({PERIOD})", line)
        if not match:
            return decision("review")
        span = interval(match[2])
        if span[1] - span[0] != 12:
            return decision("review")
        rates.append(Rate(span, cents(match[1]), line))
    rate = select(rates, interval(bill[2]))
    if rate is None or len(rates) != 2:
        return decision("review")
    return decision("analyze", total=rate.price_minor, delta=rate.price_minor - cents(bill[3]))


def rider(schedule: str, order: str) -> Row:
    terms = re.fullmatch(
        rf"Base agreement\. The recurring fee is {DOLLARS} per seat per month\. "
        rf"A signed rider replaces it with {DOLLARS} effective ({MONTH}) 1, ({YEAR})\. "
        rf"All other terms remain unchanged\.",
        schedule,
    )
    bill = re.fullmatch(rf"({MONTH}) ({YEAR}) covers ([0-9]+) seats\. Invoice {DOLLARS}\.", order)
    if not terms:
        return decision("review")
    if re.fullmatch(
        rf"{MONTH} {YEAR} invoice {DOLLARS}\. The seat roster was not supplied\.", order
    ):
        return decision("request_information", ("quantity",))
    if not bill:
        return decision("review")
    price = terms[2] if month(bill[1], bill[2]) >= month(terms[3], terms[4]) else terms[1]
    total = cents(price) * int(bill[3])
    return decision("analyze", total=total, delta=total - cents(bill[4]))


def prorated(schedule: str, order: str) -> Row:
    """One linked line, explicit partial-period fee. Never divide the annual fee."""
    terms = re.fullmatch(
        rf"The signed [\w -]+ order explicitly quotes {DOLLARS} "
        rf"for the prorated ({SHORT}) period and {DOLLARS} for a full year\.",
        schedule,
    )
    bill = re.fullmatch(rf"The invoice for ({SHORT}) is {DOLLARS}\.", order)
    if not terms or not bill:
        return decision("review")
    rate = select([Rate(interval(terms[2]), cents(terms[1]), terms[0])], interval(bill[1]))
    if rate is None or rate.period[1] - rate.period[0] >= 12:
        return decision("review")
    return decision("analyze", total=rate.price_minor, delta=rate.price_minor - cents(bill[2]))


def dated_rules(schedule: str, order: str, *, partial: bool = True) -> Row | None:
    if "signed rider" in schedule:
        return rider(schedule, order)
    if "annual charges" in schedule:
        return annual(schedule, order)
    if partial and "prorat" in schedule.lower():
        return prorated(schedule, order)
    return rules(schedule, order)
