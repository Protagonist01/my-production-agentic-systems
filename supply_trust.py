"""Opt-in Supply planner with scoped, bounded, in-memory verification history."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from fractions import Fraction
from hashlib import sha256

from supply_chain.action_contracts import Action, ReviewRequired, Shipment, options

from supply_adaptive import Evidence, Observation, Plan, Read, Signal, plan
from supply_reliability import Audit

HOUR = timedelta(hours=1)


@dataclass(frozen=True)
class Check:
    report: Observation
    requested: datetime
    probe: bool

    @property
    def sample(self) -> bool:
        """Select before any outcome is known, using server-side request identity."""
        key = (
            self.report.tenant,
            self.report.region,
            self.report.source,
            int(self.requested.timestamp()),
        )
        return sha256(repr(key).encode()).digest()[0] < 64


@dataclass(frozen=True)
class Health:
    reason: str
    weight: Fraction = Fraction(0)
    due: int = 0
    checked: int = 0
    evidence: Evidence | None = None
    mistakes: int = 0
    idle_decay_waived: bool = False


def discount(evidence: Evidence, weight: Fraction) -> Evidence:
    """Move each posterior toward the planner's 1:2 prior without changing signal odds."""
    if not 0 <= weight <= 1:
        raise ValueError("invalid weight")
    n, d = weight.as_integer_ratio()

    def mix(row: tuple[int, int]) -> tuple[int, int]:
        prior = (d - n) * sum(row)
        return 3 * n * row[0] + prior, 3 * n * row[1] + 2 * prior

    return Evidence(evidence.source, mix(evidence.clear), mix(evidence.congested))


@dataclass
class SourceTrust:
    """One audit generation. The server supplies decision and receipt clocks in order."""

    audit: Audit
    penalize_errors: bool = field(default=False, kw_only=True)
    protect_quiet: bool = field(default=False, kw_only=True)
    cautious_restart: bool = field(default=False, kw_only=True)
    requests: dict[datetime, Check] = field(default_factory=dict, init=False)
    _answers: dict[datetime, Signal] = field(default_factory=dict, init=False)
    _mistakes: set[datetime] = field(default_factory=set, init=False)
    _clock: datetime | None = field(default=None, init=False)
    _last_receipt: datetime | None = field(default=None, init=False)
    paused: bool = field(default=False, init=False)
    _last_decision: datetime | None = field(default=None, init=False)
    _restart: datetime | None = field(default=None, init=False)
    _last_probe: datetime | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        if self.cautious_restart and (not self.penalize_errors or self.protect_quiet):
            raise ValueError("restart requires the accuracy-only policy")

    def begin_decision(self, tenant: str, region: str, now: datetime) -> Health:
        """Measure demand gaps independently of incoming checks and health queries."""
        current = self.health(tenant, region, now)
        if not self.cautious_restart or current.reason in ("unavailable", "paused"):
            return current
        if self._last_decision is not None and now - self._last_decision >= 8 * HOUR:
            self._restart = now
            self._last_probe = None
            current = self.health(tenant, region, now)
        self._last_decision = now
        return current

    def reserve_probe(self, now: datetime) -> bool:
        """Rate limit attempts even if a read times out or returns invalid data."""
        if self._restart is None or (self._last_probe and now - self._last_probe < 4 * HOUR):
            return False
        self._last_probe = now
        return True

    def _advance(self, at: datetime) -> None:
        if at.utcoffset() is None or (self._clock and at < self._clock):
            raise ValueError("expected monotone server time")
        self._clock = at

    def record(self, report: Observation, now: datetime, *, probe: bool = False) -> Check:
        self._advance(now)
        audit = self.audit
        if (
            self.paused
            or len(self.requests) >= 64
            or audit.usable(report.tenant, report.region, now) is None
            or report.source != audit.source
            or report.signal not in ("clear", "congested")
            or report.observed_at.utcoffset() is None
            or report.expires_at.utcoffset() is None
            or (
                self._restart is not None
                and (not probe or now - report.observed_at > timedelta(minutes=5))
            )
            or not (audit.last_report or audit.through)
            < report.observed_at
            <= now
            < report.expires_at
            or report.observed_at in self.requests
        ):
            raise ValueError("expected a fresh report for this active audit")
        check = Check(report, now, probe)
        self.requests[report.observed_at] = check
        return check

    def verify(self, report: Observation, actual: Signal, *, received: datetime) -> bool:
        """Called only by a trusted verifier. Distinct reports may settle out of order."""
        key = report.observed_at
        check = self.requests.get(key)
        if (
            check is None
            or check.report != report
            or actual not in ("clear", "congested")
            or received.utcoffset() is None
            or received <= check.requested
        ):
            raise ValueError("unmatched verification")
        if key in self._answers:
            if actual != self._answers[key]:
                raise ValueError("conflicting verification")
            return False
        self._advance(received)
        self._last_receipt = received
        self._answers[key] = actual
        if self.penalize_errors:
            if actual != report.signal:
                self._mistakes.add(key)
            else:
                # A late older success cannot vouch for a more recent mistake.
                self._mistakes = {t for t in self._mistakes if t > key}
        recent = self.audit.recent + tuple(
            self.requests[k].report.signal == self._answers[k] for k in sorted(self._answers)[-4:]
        )
        self.paused |= recent[-4:].count(False) >= 3
        if (
            self._restart is not None
            and check.probe
            and check.requested >= self._restart
            and actual == report.signal
            and not self._mistakes
            and received - key < 8 * HOUR
            and not self.paused
        ):
            self._restart = None
        return True

    def pending(self) -> tuple[Check, ...]:
        return tuple(check for t, check in self.requests.items() if t not in self._answers)

    @property
    def newest_verified(self) -> datetime | None:
        return max(self._answers, default=None)

    def health(self, tenant: str, region: str, now: datetime) -> Health:
        # Same-tick deliveries cannot influence a decision. Require a later clock tick.
        if self._last_receipt == now:
            raise ValueError("decide before same-tick deliveries")
        self._advance(now)
        base = self.audit.usable(tenant, region, now)
        if base is None or self.paused or len(self.requests) >= 64:
            return Health("paused" if self.paused else "unavailable")
        if self._restart is not None:
            return Health("restarting", mistakes=len(self._mistakes))
        if not self.requests:
            return Health("audited", Fraction(1), evidence=base)
        matured = [k for k, c in self.requests.items() if now - c.requested >= HOUR]
        due = matured[-8:]
        checked = sum(k in self._answers for k in due)
        # Preserve raw delivery counts. Compute influence as if outstanding
        # mistakes had never returned, then apply a separate accuracy penalty.
        support = self._answers.keys() - self._mistakes
        coverage = Fraction(2 + sum(k in support for k in due), 2 + len(due))
        anchor = max(support, default=next(iter(self.requests)))
        freshness = min(
            Fraction(1),
            max(Fraction(0), Fraction((anchor + 8 * HOUR - now) // timedelta(seconds=1), 21600)),
        )
        waived = self.protect_quiet and freshness < 1 and all(k in support for k in matured)
        weight = coverage * (1 if waived else freshness) / (2 ** len(self._mistakes))
        evidence = None
        if weight > 0:
            evidence = discount(base, weight) if weight < 1 else base
        return Health(
            "stale" if weight == 0 else "audited" if weight == 1 else "discounted",
            weight,
            len(due),
            checked,
            evidence,
            len(self._mistakes),
            waived,
        )


@dataclass
class FeedbackPlanner:
    """Opt-in workflow planner. Dispatch checks separately, after assessment."""

    sources: Mapping[str, SourceTrust]
    read: Read
    checks: tuple[Check, ...] = field(default=(), init=False)
    health: dict[str, Health] = field(default_factory=dict, init=False)

    def assess(
        self,
        shipments: tuple[Shipment, ...],
        budget_minor: int,
        *,
        now: datetime,
        max_probes: int = 2,
    ) -> Plan:
        if type(max_probes) is not int or max_probes not in (1, 2):
            raise ValueError("expected one or two verification slots")
        self.checks = ()
        self.health = {}
        if len({s.tenant_id for s in shipments}) > 1:
            raise ValueError("mixed tenant portfolio")
        for fact in shipments:
            if fact.region in self.sources and fact.region not in self.health:
                self.health[fact.region] = self.sources[fact.region].begin_decision(
                    fact.tenant_id, fact.region, now
                )
        evidence = {r: h.evidence for r, h in self.health.items() if h.evidence is not None}

        def fetch(tenant: str, region: str, probe: bool = False) -> Observation | None:
            report = self.read(tenant, region)
            if not isinstance(report, Observation) or (tenant, region) != (
                report.tenant,
                report.region,
            ):
                return None
            check = self.sources[region].record(report, now, probe=probe)
            self.checks += (check,)
            return report

        decision = plan(shipments, budget_minor, now=now, read=fetch, evidence=evidence)
        # Lock the actions before probing. Prioritize regions with more delay cost at risk.
        # Limit only verification work. Never constrain reads used to form the plan.
        spare = min(max_probes, 2 - len(decision.steps))
        if spare and any(h.reason == "restarting" for h in self.health.values()):
            exposure: dict[str, int] = {}
            for fact in shipments:
                region = fact.region
                if region not in self.health or self.health[region].reason != "restarting":
                    continue
                if fact.shipment_id in decision.withheld or len(options(fact, now)) < 2:
                    continue
                exposure[region] = (
                    exposure.get(region, 0)
                    + fact.estimated_delay_hours * fact.delay_cost_minor_per_hour
                )
            for region in sorted(exposure, key=lambda r: (-exposure[r], r)):
                if not spare:
                    break
                if self.sources[region].reserve_probe(now):
                    spare -= 1
                    try:
                        fetch(shipments[0].tenant_id, region, True)
                    except (OSError, TypeError, ValueError):
                        pass
        # The original stale-source policy uses at most one remaining read.
        if spare:
            candidates = []
            for fact in shipments:
                region = fact.region
                if region not in self.health or self.health[region].reason != "stale":
                    continue
                last = next(reversed(self.sources[region].requests.values())).requested
                try:
                    if now - last >= 4 * HOUR and len(options(fact, now)) > 1:
                        candidates.append((last, region, fact.tenant_id))
                except ReviewRequired:
                    continue
            if candidates:
                _, region, tenant = min(candidates)
                try:
                    fetch(tenant, region, True)
                except (OSError, TypeError, ValueError):
                    pass
        return decision

    def __call__(
        self, shipments: tuple[Shipment, ...], budget_minor: int, *, now: datetime
    ) -> dict[str, Action]:
        return self.assess(shipments, budget_minor, now=now).actions
