"""Evaluator only. Reconstruct the exposed v2 cases and attribute realized costs."""

import json
import random
from collections.abc import Mapping

from supply_chain.action_contracts import POLICY, Action
from supply_chain.simulator import NOW, Scenario, do_nothing, realized_cost

from supply_adaptive import Observation, plan
from supply_adaptive_study import SEEDS, mixed


def conditions(seed: int, reports: Mapping[str, Observation]) -> dict[str, str]:
    """Repeat the v2 draw order, checking alignment against the archived signal."""
    rng = random.Random(f"supply-mixed-v2-{seed}")
    result = {}
    for region in ("east", "north", "west"):
        clear = rng.randrange(3) == 0
        signal = "clear" if clear == (rng.random() < 0.85) else "congested"
        if reports[region].signal != signal:
            raise ValueError("v2 random stream changed")
        result[region] = "clear" if clear else "congested"
    return result


def cost(world: Scenario, actions: Mapping[str, Action]) -> int:
    return realized_cost(world, actions)["total_minor"] // 100


def review() -> dict[str, object]:
    hours = {key: [[0, 0, 0] for _ in range(3)] for key in ("clear", "congested")}
    losses = []
    for seed in SEEDS:
        world, reports = mixed(seed)
        facts = world.agent_input()
        truth = conditions(seed, reports)
        budget = POLICY.event_cap_minor
        prior = plan(facts, budget, now=NOW)

        def observe(
            tenant: str, region: str, feed: dict[str, Observation] = reports
        ) -> Observation:
            return feed[region]

        agent = plan(facts, budget, now=NOW, read=observe)
        waiting = cost(world, do_nothing(facts))
        before = cost(world, prior.actions)
        after = cost(world, agent.actions)
        seen = {s.region: s.signal for s in agent.steps}
        details = []
        for fact, h in zip(facts, world.hidden, strict=True):
            if fact.shipment_id != h.shipment_id:
                raise ValueError("shipment mismatch")
            if not fact.capacity:
                continue
            wait, fast, route = h.remaining_hours
            band = min(2, fact.estimated_delay_hours // 6)
            row = hours[truth[fact.region]][band]
            row[0] += 1
            row[1] += wait - fast
            row[2] += wait - route
            key = fact.shipment_id
            old, new = prior.actions[key], agent.actions[key]
            if old == new == "wait":
                continue
            hourly = fact.delay_cost_minor_per_hour // 100
            costs = {
                "wait": wait * hourly,
                "expedite": 20 + fast * hourly,
                "reroute": 80 + route * hourly,
            }
            details.append(
                dict(
                    parcel=key,
                    region=fact.region,
                    actual=truth[fact.region],
                    signal=seen.get(fact.region),
                    before=old,
                    after=new,
                    change=costs[new] - costs[old],
                    excess=costs[new] - costs["wait"],
                )
            )
        if after > waiting:
            losses.append(
                dict(
                    seed=seed,
                    waiting=waiting,
                    prior_excess=before - waiting,
                    report_change=after - before,
                    final_excess=after - waiting,
                    reads=[
                        dict(region=s.region, signal=s.signal, actual=truth[s.region])
                        for s in agent.steps
                    ],
                    parcels=details,
                )
            )
    return dict(unit="SIM", losses=losses, training_hours=hours)


if __name__ == "__main__":
    print(json.dumps(review(), sort_keys=True, indent=2))
