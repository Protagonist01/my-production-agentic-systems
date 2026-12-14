"""One assessment policy for the authenticated monthly SIM workflow.

The ledger independently recalculates the command. No research scorer or USD
agreement can supply a financial value here.
"""

import json
from typing import Any, Protocol

from revenue_integrity.billing_contracts import BillingInput
from revenue_integrity.extraction import ParsedTerms, SyntheticDocument, reconcile_extracted
from revenue_integrity.reconcile import Reconciliation, reconcile


class Claim(Protocol):
    @property
    def field(self) -> str: ...
    @property
    def quote(self) -> str: ...
    @property
    def value(self) -> int | None: ...


def verify_claims(
    citations: list[dict[str, Any]], evidence: tuple[Claim, ...]
) -> list[dict[str, Any]]:
    """Bind both model fields to unique lines from the verified source."""
    required = {"unit_price_minor", "seats"}
    selected = [c for c in citations if c["field"] in required]
    by_field = {c["field"]: c for c in selected}
    if len(selected) != 2 or set(by_field) != required:
        raise ValueError("incomplete source")
    verified = []
    for claim in evidence:
        citation = by_field.pop(claim.field, None)
        if not citation or claim.quote != citation["quote"]:
            raise ValueError("unsupported evidence")
        name, _, raw = claim.quote.partition("=")
        value = json.loads(raw)
        if name != claim.field or type(value) is not type(claim.value) or value != claim.value:
            raise ValueError("inconsistent claim")
        verified.append(citation)
    if by_field:
        raise ValueError("missing claim")
    return verified


def verified_subscription(
    current: BillingInput, document: SyntheticDocument, parsed: ParsedTerms
) -> Reconciliation:
    """A coincidentally equal total never establishes equal contractual terms."""
    result = reconcile_extracted(current, document, parsed)
    if current.terms != parsed.terms or result != reconcile(current):
        raise ValueError("source terms conflict with stored subscription")
    return result


def route(result: Reconciliation, parsed: ParsedTerms) -> tuple[str, str]:
    if result.disposition == "review":
        missing = parsed.terms.unit_price_minor is None or parsed.terms.seats is None
        return ("request_information" if missing else "review"), result.reasons[0]
    if result.delta_minor is None or result.should_be_minor is None:
        return "review", "incomplete_reconciliation"
    if result.delta_minor == 0:
        return "no_change", "invoice_already_correct"
    if abs(result.delta_minor) > 10000:
        return "review", "adjustment_above_cap"
    return "proposable", "constructed_source_and_stored_facts_agree"
