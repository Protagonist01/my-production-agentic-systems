"""Paired, read-only SIM comparison. python supply_adaptive_study.py prints the report."""

import json
import random
from collections import Counter
from datetime import timedelta

from supply_chain.action_contracts import POLICY, Shipment
from supply_chain.simulator import (
    FAMILIES,
    NOW,
    HiddenOutcome,
    Scenario,
    allocate,
    do_nothing,
    make_scenario,
    realized_cost,
    rules,
)

from supply_adaptive import Observation, Signal, plan

SEEDS = range(41001, 41033)


def mixed(seed: int, *, flat: bool = False) -> tuple[Scenario, dict[str, Observation]]:
    """Invented lane shocks and imperfect bulletins. Generate reports before outcomes."""
    rng = random.Random(f"supply-mixed-v2-{seed}")
    conditions: dict[str, bool] = {}
    reports = {}
    for r in ("east", "north", "west"):
        clear = conditions[r] = rng.randrange(3) == 0
        signal: Signal = "clear" if clear == (rng.random() < 0.85) else "congested"
        reports[r] = Observation(
            "simulated", r, NOW - timedelta(minutes=2), NOW + timedelta(minutes=10), signal
        )
    facts = []
    hidden = []
    for i in range(12):
        region = tuple(conditions)[i % 3]
        hourly = rng.choice((500, 1000, 2000, 3000))
        delay = rng.randint(1, 20)
        fact = Shipment(
            tenant_id="simulated",
            shipment_id=f"parcel-{i}",
            region=region,
            observed_at=NOW - timedelta(minutes=4),
            expires_at=NOW + timedelta(minutes=15),
            estimated_delay_hours=delay,
            delay_cost_minor_per_hour=1000 if flat else hourly,
            capacity=int(rng.random() >= 0.1),
        )
        facts.append(fact)
        actual = max(0, delay + rng.randint(-3, 3))
        if conditions[region]:
            fast, route = rng.randint(1, 5), rng.randint(6, 13)
        else:
            fast, route = rng.randint(-3, 2), rng.randint(-2, 7)
        # A missed connection can erase much of a reroute's benefit.
        if rng.random() < 0.15:
            route -= 5
        hidden.append(
            HiddenOutcome(fact.shipment_id, (actual, max(0, actual - fast), max(0, actual - route)))
        )
    world = Scenario(
        f"mixed-{seed}",
        "holdout",
        "regional_disruption",
        "lanes-v2",
        seed,
        "connection-risk-v2",
        tuple(facts),
        tuple(hidden),
    )
    return world, reports


def compare(cases: list[tuple[Scenario, dict[str, Observation]]]) -> dict[str, dict[str, int]]:
    results: dict[str, Counter[str]] = {}
    for world, reports in cases:
        facts = world.agent_input()

        def observe(
            tenant: str, region: str, feed: dict[str, Observation] = reports
        ) -> Observation | None:
            return feed.get(region)

        eligible = {
            s.shipment_id
            for s in facts
            if s.facts_complete and not s.alert_conflict and s.observed_at <= NOW < s.expires_at
        }
        base = plan(facts, POLICY.event_cap_minor, now=NOW)
        agent = plan(facts, POLICY.event_cap_minor, now=NOW, read=observe)
        policies = {
            "wait": do_nothing(facts),
            "rules": rules(facts),
            "original": allocate(facts),
            "revised": base.actions,
            "agent": agent.actions,
        }
        reference = realized_cost(world, policies["wait"])["total_minor"]
        for name, actions in policies.items():
            row = results.setdefault(name, Counter())
            cost = realized_cost(world, actions)
            diff = cost["total_minor"] - reference
            row.update(cost)
            row.update(
                incidents=1,
                wins=int(diff < 0),
                ties=int(diff == 0),
                losses=int(diff > 0),
                excess_minor=diff,
                paid=sum(a != "wait" for a in actions.values()),
                missing_eligible=len(eligible - actions.keys()),
            )
            row["worst_excess_minor"] = max(row.get("worst_excess_minor", diff), diff)
        results["agent"].update(
            reads=len(agent.steps),
            unknown=sum(s.signal == "unknown" for s in agent.steps),
            revisions=sum(bool(s.changed) for s in agent.steps),
        )
    return {k: dict(v) for k, v in results.items()}


def study() -> dict[str, object]:
    from dataclasses import replace

    primary = [mixed(i) for i in SEEDS]
    flipped = [
        (
            w,
            {
                k: replace(o, signal="congested" if o.signal == "clear" else "clear")
                for k, o in feed.items()
            },
        )
        for w, feed in primary
    ]
    return {
        "protocol": "supply-adaptive-v2",
        "unit": "SIM hundredths",
        "release_allowed": False,
        "mixed": compare(primary),
        "no_feed": compare([(w, {}) for w, _ in primary]),
        "inverted": compare(flipped),
        "flat": compare([mixed(i, flat=True) for i in SEEDS]),
        "legacy": compare([(make_scenario("holdout", f, i), {}) for f in FAMILIES for i in SEEDS]),
    }


if __name__ == "__main__":
    print(json.dumps(study(), indent=2, sort_keys=True))
