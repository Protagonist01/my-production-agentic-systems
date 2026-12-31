"""Supply v3. Historical source reliability is server-owned, never model-provided."""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from fractions import Fraction

from supply_chain.action_contracts import Action, Option, Shipment

from supply_adaptive import Evidence, Observation, Plan, Read, Signal, plan, value


@dataclass(frozen=True)
class Audit:
    """Prior independently checked reports for a single source and region."""

    tenant: str
    region: str
    source: str
    through: datetime
    actual_clear: int
    reported_clear_when_clear: int
    actual_congested: int
    reported_clear_when_congested: int
    recent: tuple[bool, ...] = ()
    last_report: datetime | None = None
    last_check: datetime | None = None

    @property
    def paused(self) -> bool:
        return self.recent.count(False) >= 3

    def verified(self, report: Observation, actual: Signal, *, checked_at: datetime) -> "Audit":
        """Trusted, chronological post-incident evidence. Reopening requires a new audit."""
        if (
            self.paused
            or (self.tenant, self.region, self.source)
            != (report.tenant, report.region, report.source)
            or report.signal not in ("clear", "congested")
            or actual not in ("clear", "congested")
            or checked_at.utcoffset() is None
            or report.observed_at.utcoffset() is None
            or not (self.last_report or self.through) < report.observed_at < checked_at
            or checked_at <= (self.last_check or self.through)
        ):
            raise ValueError("expected a new verified observation for this active source")
        return replace(
            self,
            recent=(*self.recent[-3:], report.signal == actual),
            last_report=report.observed_at,
            last_check=checked_at,
        )

    def usable(self, tenant: str, region: str, now: datetime) -> Evidence | None:
        if (
            not self.source
            or self.paused
            or (self.last_check is not None and self.last_check >= now)
            or (self.tenant, self.region) != (tenant, region)
            or self.through.utcoffset() is None
            or now.utcoffset() is None
            or not timedelta(0) < now - self.through <= timedelta(days=7)
        ):
            return None
        a, b = self.actual_clear, self.actual_congested
        x, y = self.reported_clear_when_clear, self.reported_clear_when_congested
        if (
            any(type(n) is not int for n in (a, b, x, y))
            or min(a, b) < 6
            or not 0 <= x <= a
            or not 0 <= y <= b
        ):
            return None
        # Add one observed report of each type per true class. A constant or
        # inverted reporter has no demonstrated positive discriminatory power.
        hit, false = (x + 1) * (b + 2), (y + 1) * (a + 2)
        scale = (a + 2) * (b + 2)
        if (hit - false) * 5 < scale:
            return None
        # Prior odds of clear vs congested are 1:2. Preserve joint masses so
        # query selection and action selection use the same uncertainty model.
        return Evidence(self.source, (hit, 2 * false), (scale - hit, 2 * (scale - false)))


# Frozen v2 development aggregates. Each row is count, total expedite hours
# saved, total reroute hours saved. Regenerate with supply_loss_review.py.
HOURS = {
    "clear": ((25, 48, 75), (35, 102, 242), (63, 200, 545)),
    "congested": ((54, -27, 4), (63, -33, 76), (95, -51, 185)),
}


def calibrated(fact: Shipment, option: Option, signal: Signal) -> int:
    """Net benefit in 1/3000 minor units, mean hours rounded to thousandths of an hour."""
    if option.action == "wait":
        return 0
    band = min(2, fact.estimated_delay_hours // 6)

    def estimate(condition: str) -> int:
        count, fast, route = HOURS[condition][band]
        total = fast if option.action == "expedite" else route
        hours = min(fact.estimated_delay_hours * 1000, round(Fraction(1000 * total, count)))
        return hours * fact.delay_cost_minor_per_hour - 1000 * option.cost_minor

    if signal == "unknown":
        return estimate("clear") + 2 * estimate("congested")
    return 3 * estimate(signal)


@dataclass(frozen=True)
class ReliablePlanner:
    """Opt-in SupplyWorkflow planner. No authority over eligibility or commitment."""

    audits: Mapping[str, Audit]
    read: Read | None
    # Refitted hours remain an experimental comparator after the reversal stress test.
    adjust_hours: bool = False

    def assess(self, shipments: tuple[Shipment, ...], budget_minor: int, *, now: datetime) -> Plan:
        evidence = {}
        for fact in shipments:
            audit = self.audits.get(fact.region)
            if audit is not None:
                trusted = audit.usable(fact.tenant_id, fact.region, now)
                if trusted is not None:
                    evidence[fact.region] = trusted
        return plan(
            shipments,
            budget_minor,
            now=now,
            read=self.read,
            evidence=evidence,
            estimates=calibrated if self.adjust_hours else value,
        )

    def __call__(
        self, shipments: tuple[Shipment, ...], budget_minor: int, *, now: datetime
    ) -> dict[str, Action]:
        return self.assess(shipments, budget_minor, now=now).actions
