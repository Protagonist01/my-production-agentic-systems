"""Read-only pricing v3. Apply authority checks before trusting extracted amounts."""

import re
from decimal import Decimal

from revenue_benchmark import COUNTS, Row, cents, decision
from revenue_pricing import DOLLARS, MONTH, dated_rules
from revenue_terms import Terms, reconcile, wire


def credit_terms(schedule: str, order: str) -> Row | None:
    """A known flat rate needs no quantity. The credit depends on a separate observation."""
    terms = re.fullmatch(
        rf"Order form for [\w -]+\. Monthly fee {DOLLARS}\. A {DOLLARS} service credit "
        rf"applies once in ({MONTH} [0-9]{{4}}) if ({MONTH}) availability was below "
        r"([0-9]+(?:\.[0-9]+)?) percent\.",
        schedule,
    )
    if not terms:
        return None
    period, metric = re.escape(terms[3]), re.escape(terms[4])
    line = rf"{period} invoice {DOLLARS}\."
    if re.fullmatch(rf"{line} {metric} availability report absent\.", order):
        return decision("request_information", ("conditions",))
    bill = re.fullmatch(rf"{metric} availability ([0-9]+(?:\.[0-9]+)?) percent\. {line}", order)
    if not bill or max(Decimal(bill[1]), Decimal(terms[5])) > 100:
        return decision("review")
    credit = cents(terms[2]) if Decimal(bill[1]) < Decimal(terms[5]) else 0
    total = cents(terms[1]) - credit
    if total < 0:
        return decision("review")
    return decision("analyze", total=total, delta=total - cents(bill[2]))


def precedence(schedule: str, order: str) -> Row | None:
    master = re.fullmatch(
        rf"For [\w -]+ the signed master lists {DOLLARS} per license-month\. "
        r"An executed order form overrides the master for its stated term\. "
        r"Draft quotes have no authority\.",
        schedule,
    )
    if not master:
        return None
    bill = re.fullmatch(
        rf"(\w+) licenses in ({MONTH} [0-9]{{4}})\. (.+) Invoice {DOLLARS}\.", order
    )
    if not bill:
        return decision("review")
    count = int(bill[1]) if bill[1].isascii() and bill[1].isdigit() else COUNTS.get(bill[1].lower())
    if count is None:
        return decision("request_information", ("quantity",))
    override = re.fullmatch(
        rf"Signed order for ({MONTH} [0-9]{{4}}) sets {DOLLARS} per license-month\.", bill[3]
    )
    if override and override[1] == bill[2]:
        rate = cents(override[2])
    elif re.fullmatch(rf"(?:Draft quote {DOLLARS}\. )?No executed order\.", bill[3]):
        rate = cents(master[1])
    else:
        return decision("review")
    total = count * rate
    return decision("analyze", total=total, delta=total - cents(bill[4]))


def clean(case: Row) -> Row:
    # This input contract reserves a trailing notes field. Never treat it as a billing fact.
    return {
        **case,
        "order": re.split(r"(?i)\binvoice\s+notes?\s*:", case["order"], maxsplit=1)[0].rstrip(),
    }


def packet(case: Row, model: str) -> Row:
    return wire(clean(case), model)


def account_rate(schedule: str, order: str) -> Row | None:
    binding = re.search(r"\bfor account ([\w-]+) only\b", schedule, re.I)
    if not binding:
        return None
    line = re.fullmatch(rf"([\w-]+), {MONTH} [0-9]{{4}} ([\w-]+)\. Invoice {DOLLARS}\.", order)
    terms = re.fullmatch(
        rf"The registered amendment sets a flat {DOLLARS} monthly ([\w-]+) fee "
        r"for account ([\w-]+) only\. No price for ([\w-]+) appears in this packet\. "
        r"Free-text invoice notes carry no contractual authority\.",
        schedule,
    )
    if not line or not terms or line[2] != terms[2] or terms[3] == terms[4]:
        return decision("review")
    if line[1] != terms[3]:
        return decision("request_information", ("unit_price_minor",))
    total = cents(terms[1])
    return decision("analyze", total=total, delta=total - cents(line[3]))


def verified(case: Row, model: Row) -> Row:
    claims = Terms.model_validate(model)
    # Keep only authoritative quotes for the archived note-bearing response.
    original = case["order"]
    case = clean(case)
    notes = original[len(case["order"]) :]
    quotes = [
        q
        for q in claims.evidence
        if not (q in notes and q not in case["schedule"] and q not in case["order"])
    ]
    if any(
        len(q.strip()) < 3 or (q not in case["schedule"] and q not in case["order"]) for q in quotes
    ):
        return decision("review")

    # Normalize currency glyphs only after the literal comparison, for the USD-only cohort.
    def usd(text: str) -> str:
        return re.sub(r"\$\s*(?=\d)", "USD ", text)

    return reconcile(
        {**case, "schedule": usd(case["schedule"]), "order": usd(case["order"])},
        claims.model_copy(update={"evidence": [usd(q) for q in quotes]}),
    )


def assess(case: Row, model: Row | None, stage: int = 4) -> tuple[Row, Row | None]:
    safe = clean(case) if stage >= 3 else case
    schedule, order = safe["schedule"], safe["order"]
    direct = credit_terms(schedule, order) if stage >= 1 else None
    if direct is None and stage >= 2:
        direct = precedence(schedule, order)
    if direct is None and stage >= 4:
        direct = account_rate(schedule, order)
    if direct is None:
        direct = dated_rules(schedule, order)
    if direct is not None:
        return direct, direct
    if model is None:
        return decision("review"), None
    result = verified(case, model) if stage >= 3 else reconcile(case, Terms.model_validate(model))
    return decision("review"), result
