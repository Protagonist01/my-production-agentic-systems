"""V8 read-only fee extensions. Packet quantity is approved, inclusive and final."""

import re

from pydantic import ValidationError

from revenue_benchmark import Row, decision
from revenue_commercial import locate
from revenue_obligations import Packet, resolve
from revenue_resilient import Failure, assess, strict_rate
from revenue_terms import Terms


def normalize(text: str, unit: str) -> tuple[str, str] | None:
    """Accept only explicit inclusive travel and recurring full-month stipends."""
    clause = " ".join(text.split())
    travel = re.fullmatch(r"(.+ per hour) \(to include travel time\)\.?", clause, re.I)
    stipend = re.fullmatch(
        r"(?:a )?stipend of ((?:USD *\$?|US\$|\$) *[0-9,.]+ per month)\.?", clause, re.I
    )
    if unit == "hour" and travel and strict_rate(travel[1], unit):
        return travel[1], "inclusive_hours"
    if unit == "month" and stipend and strict_rate(stipend[1], unit):
        return stipend[1], "monthly_stipend"
    return None


def verify(packet: Packet, answer: Row | None, *, outage: Failure | None = None) -> tuple[Row, str]:
    doc, _ = resolve(packet)
    extension = normalize(doc.excerpt, packet.unit) if doc and doc.excerpt else None
    if not extension or not doc or not doc.excerpt:
        return assess(packet, answer, outage=outage)
    core, kind = extension
    facts = packet.observations
    if kind == "inclusive_hours":
        # Never add travel to the approved quantity twice. Reject partial breakdowns.
        if "service_hours" in facts or "travel_hours" in facts:
            service = facts.get("service_hours", -1)
            travel = facts.get("travel_hours", -1)
            if min(service, travel) < 0 or service + travel != packet.quantity:
                return decision("review"), "unreconciled_hours"
    elif facts.get("full_month", 1) != 1:
        return decision("review"), "partial_month"
    if answer is not None:
        try:
            claims = Terms.model_validate(answer)
        except ValidationError:
            return decision("review"), "invalid_response"
        if (
            len(claims.evidence) != 1
            or not (hit := locate(doc.excerpt, claims.evidence[0]))
            or hit.original.strip() != doc.excerpt.strip()
        ):
            return decision("review"), "unsupported_citation"
        # Only after checking the complete original quote, project both to the
        # existing verifier's canonical fee grammar. Keep source objects unchanged.
        answer = {**answer, "evidence": [core]}
    documents = [
        d.model_copy(update={"excerpt": core}) if d.document == doc.document else d
        for d in packet.documents
    ]
    result, why = assess(packet.model_copy(update={"documents": documents}), answer, outage=outage)
    return result, kind + ":" + why
