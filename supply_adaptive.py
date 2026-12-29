"""Opt-in incident planner. Only public facts and scoped observations enter this loop."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from fractions import Fraction
from typing import Literal

from supply_chain.action_contracts import POLICY, Action, Option, ReviewRequired, Shipment, options

Signal = Literal["clear", "congested", "unknown"]
# Equally weighted sensitivity points in hours, including potential harm.
SAVINGS: dict[Action, tuple[tuple[int, ...], tuple[int, ...]]] = {
    "expedite": ((2, 3, 4), (-2, 0, 2)),
    "reroute": ((7, 10, 12), (-1, 3, 6)),
}


@dataclass(frozen=True)
class Observation:
    tenant: str
    region: str
    observed_at: datetime
    expires_at: datetime
    signal: Signal
    source: str = ""


Read = Callable[[str, str], Observation | None]


@dataclass(frozen=True)
class Step:
    region: str
    signal: Signal
    changed: tuple[str, ...]
    clear_probability: float | None = None


@dataclass(frozen=True)
class Plan:
    actions: dict[str, Action]
    steps: tuple[Step, ...]
    withheld: dict[str, str]


def value(fact: Shipment, option: Option, signal: Signal) -> int:
    """Expected net gain in ninths of a minor unit. Keep exact integer ties."""
    if option.action == "wait":
        return 0
    clear, slow = SAVINGS[option.action]
    match signal:
        case "clear":
            sample = clear * 3
        case "congested":
            sample = slow * 3
        case "unknown":
            sample = clear + slow * 2
    saved = sum(min(fact.estimated_delay_hours, h) for h in sample)
    return saved * fact.delay_cost_minor_per_hour - 9 * option.cost_minor


@dataclass(frozen=True)
class Evidence:
    """Relative joint masses (actual clear, actual congested) by observed signal."""

    source: str
    clear: tuple[int, int]
    congested: tuple[int, int]

    def posterior(self, signal: Signal) -> Fraction:
        if signal == "unknown":
            return Fraction(1, 3)
        row = self.clear if signal == "clear" else self.congested
        return Fraction(row[0], sum(row))


def plan(
    shipments: tuple[Shipment, ...],
    budget_minor: int,
    *,
    now: datetime,
    read: Read | None = None,
    evidence: Mapping[str, Evidence] | None = None,
    estimates: Callable[[Shipment, Option, Signal], int] = value,
) -> Plan:
    """Spend a bounded observation budget only when it can improve the plan."""
    if len(shipments) > 12 or len({s.shipment_id for s in shipments}) != len(shipments):
        raise ValueError("expected at most twelve distinct shipments")
    if len({s.tenant_id for s in shipments}) > 1 or not 0 <= budget_minor <= POLICY.event_cap_minor:
        raise ValueError("invalid portfolio scope or budget")
    if now.utcoffset() is None:
        raise ValueError("aware clock required")
    rows: list[tuple[Shipment, tuple[Option, ...]]] = []
    withheld: dict[str, str] = {}
    for fact in sorted(shipments, key=lambda s: s.shipment_id):
        try:
            rows.append((fact, options(fact, now)))
        except ReviewRequired as exc:
            withheld[fact.shipment_id] = str(exc)

    def optimize(signals: Mapping[str, Signal]) -> tuple[Fraction, dict[str, Action]]:
        # Maximize expected gain across the portfolio. Prefer less spend on ties.
        states: dict[int, tuple[Fraction, tuple[Action, ...]]] = {0: (Fraction(0), ())}
        for fact, choices in rows:
            updated: dict[int, tuple[Fraction, tuple[Action, ...]]] = {}
            for option in choices:
                signal = signals.get(fact.region, "unknown")
                if evidence is None or signal == "unknown":
                    gain = Fraction(estimates(fact, option, signal))
                else:
                    p = evidence[fact.region].posterior(signal)
                    gain = p * estimates(fact, option, "clear") + (1 - p) * estimates(
                        fact, option, "congested"
                    )
                if option.action != "wait" and gain <= 0:
                    continue
                for spent, (score, path) in states.items():
                    cost = spent + option.cost_minor
                    if cost > budget_minor:
                        continue
                    candidate = score + gain, (*path, option.action)
                    if cost not in updated or candidate > updated[cost]:
                        updated[cost] = candidate
            states = updated
        best = max(states, key=lambda k: (states[k][0], -k))
        score, actions = states[best]
        return score, {row[0].shipment_id: a for row, a in zip(rows, actions, strict=True)}

    known: dict[str, Signal] = {}
    steps: list[Step] = []
    score, actions = optimize(known)
    regions = {s.region for s, choices in rows if len(choices) > 1}
    while read is not None and len(steps) < 2:
        # Recompute marginal value after each observation, including budget displacement.
        best_gain = Fraction(0)
        selected = None
        for region in sorted(regions - known.keys()):
            if evidence is not None and region not in evidence:
                continue
            clear, _ = optimize({**known, region: "clear"})
            slow, _ = optimize({**known, region: "congested"})
            a, b = (
                (1, 2)
                if evidence is None
                else (sum(evidence[region].clear), sum(evidence[region].congested))
            )
            gain = (a * clear + b * slow) / (a + b) - score
            if gain > best_gain:
                best_gain, selected = gain, region
        if selected is None:
            break
        tenant = rows[0][0].tenant_id
        signal: Signal = "unknown"
        try:
            observation = read(tenant, selected)
            if (
                isinstance(observation, Observation)
                and observation.tenant == tenant
                and observation.region == selected
                and (evidence is None or observation.source == evidence[selected].source)
                and observation.observed_at <= now < observation.expires_at
                and observation.signal in ("clear", "congested")
            ):
                signal = observation.signal
        except (OSError, ValueError, TypeError):
            pass  # Never retry or interpret unavailable evidence as clear.
        known[selected] = signal
        previous = actions
        score, actions = optimize(known)
        changed = tuple(k for k, a in actions.items() if previous[k] != a)
        probability = None if evidence is None else float(evidence[selected].posterior(signal))
        steps.append(Step(selected, signal, changed, probability))
    return Plan(actions, tuple(steps), withheld)


def planner(read: Read | None = None) -> Callable[..., dict[str, Action]]:
    """SupplyWorkflow planner injection. Ledger, authority and approval stay server-owned."""

    def choose(
        shipments: tuple[Shipment, ...], budget_minor: int, *, now: datetime
    ) -> dict[str, Action]:
        return plan(shipments, budget_minor, now=now, read=read).actions

    return choose
