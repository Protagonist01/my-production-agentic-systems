"""Fresh paired shadow trials. No network, runtime writes or model calls."""

import json
import random
from collections import Counter
from datetime import timedelta

from supply_chain.action_contracts import POLICY, Shipment
from supply_chain.simulator import NOW, HiddenOutcome, Scenario, do_nothing, realized_cost

from supply_adaptive import Observation, Plan, plan
from supply_reliability import Audit, ReliablePlanner, calibrated

SEEDS = range(53001, 53129)
REGIONS = ("east", "north", "west")
MODES = ("mixed", "stable", "noisy", "inverted", "sudden_flip", "always_clear", "missing", "flat")


def incident(seed: int, flat: bool = False) -> tuple[Scenario, dict[str, bool]]:
    """Shared storm, different regional prevalence, connection shocks and prices."""
    rng = random.Random(f"storm-v3-{seed}")
    severe = rng.random() < 0.4
    truth = {r: rng.random() < (0.12 if severe else 0.55) for r in REGIONS}
    facts = []
    outcomes = []
    for i in range(12):
        region = REGIONS[i % 3]
        price = rng.choice((500, 1000, 1500, 2500, 3500))
        delay = rng.randint(2, 24)
        fact = Shipment(
            tenant_id="simulated",
            shipment_id=f"shipment-{i}",
            region=region,
            observed_at=NOW - timedelta(minutes=3),
            expires_at=NOW + timedelta(minutes=12),
            estimated_delay_hours=delay,
            delay_cost_minor_per_hour=1000 if flat else price,
            capacity=int(rng.random() > 0.12),
        )
        facts.append(fact)
        wait = max(0, delay + rng.randint(-4, 4) + int(severe))
        fast = rng.randint(1, 5) if truth[region] else rng.randint(-3, 2)
        route = rng.randint(5, 14) if truth[region] else rng.randint(-3, 8)
        if rng.random() < (0.28 if severe else 0.12):
            route -= rng.randint(3, 7)
        outcomes.append(
            HiddenOutcome(fact.shipment_id, (wait, max(0, wait - fast), max(0, wait - route)))
        )
    return Scenario(
        f"storm-{seed}",
        "holdout",
        "regional_disruption",
        "storm-v3",
        seed,
        "shared-shock-v3",
        tuple(facts),
        tuple(outcomes),
    ), truth


def feed(
    seed: int, mode: str, truth: dict[str, bool]
) -> tuple[dict[str, Audit], dict[str, Observation]]:
    """Only the evaluator sees truth. Audits use separate historical draws."""
    if mode not in MODES:
        raise ValueError("unknown scenario")
    history = {}
    reports = {}
    for i, region in enumerate(REGIONS):
        rng = random.Random(f"source-history-v3-{seed}-{region}")
        reliability = {"stable": 0.9, "noisy": 0.5, "inverted": 0.1, "sudden_flip": 0.9}.get(
            mode, (0.92, 0.70, 0.48)[(seed + i) % 3]
        )
        # Historical audit sample stratified by independently verified condition.
        tp = sum(rng.random() < reliability for _ in range(12))
        fp = sum(rng.random() >= reliability for _ in range(12))
        source = f"lane-{region}"
        history[region] = Audit(
            "simulated",
            region,
            source,
            NOW - timedelta(days=1),
            12,
            12 if mode == "always_clear" else tp,
            12,
            12 if mode == "always_clear" else fp,
        )
        if mode == "missing":
            continue
        draw = random.Random(f"bulletin-v3-{seed}-{region}").random()
        correct = draw < reliability
        if mode == "sudden_flip":
            correct = not correct
        clear = truth[region] == correct or mode == "always_clear"
        reports[region] = Observation(
            "simulated",
            region,
            NOW - timedelta(minutes=1),
            NOW + timedelta(minutes=8),
            "clear" if clear else "congested",
            source,
        )
    return history, reports


def compare(
    world: Scenario, history: dict[str, Audit], reports: dict[str, Observation]
) -> dict[str, Plan]:
    facts = world.agent_input()

    def read(tenant: str, region: str) -> Observation | None:
        return reports.get(region)

    budget = POLICY.event_cap_minor
    return {
        "wait": Plan(do_nothing(facts), (), {}),
        "v2_prior": plan(facts, budget, now=NOW),
        "v2": plan(facts, budget, now=NOW, read=read),
        "trust_only": ReliablePlanner(history, read, False).assess(facts, budget, now=NOW),
        "hours_only": ReliablePlanner({}, None, True).assess(facts, budget, now=NOW),
        "hours_full_trust": plan(facts, budget, now=NOW, read=read, estimates=calibrated),
        "v3": ReliablePlanner(history, read, True).assess(facts, budget, now=NOW),
    }


def interval(deltas: list[int]) -> list[float]:
    """Resample whole incidents, keeping regional dependence intact."""
    rng = random.Random(530)
    n = len(deltas)
    means = sorted(sum(rng.choices(deltas, k=n)) / (100 * n) for _ in range(5000))
    return [round(means[i], 2) for i in (124, 4874)]


def evaluate(mode: str) -> dict[str, object]:
    totals: dict[str, Counter[str]] = {}
    deltas: dict[str, list[int]] = {k: [] for k in ("wait", "v2", "hours_only", "hours_full_trust")}
    for seed in SEEDS:
        world, truth = incident(seed, mode == "flat")
        history, reports = feed(seed, mode, truth)
        plans = compare(world, history, reports)
        costs = {name: realized_cost(world, p.actions) for name, p in plans.items()}
        for name, p in plans.items():
            row = totals.setdefault(name, Counter())
            result = costs[name]
            row.update(result)
            diff = result["total_minor"] - costs["wait"]["total_minor"]
            row.update(
                wins=int(diff < 0),
                ties=int(diff == 0),
                losses=int(diff > 0),
                reads=len(p.steps),
                changes=sum(bool(s.changed) for s in p.steps),
                wrong_signals=sum(
                    s.signal != "unknown" and (s.signal == "clear") != truth[s.region]
                    for s in p.steps
                ),
                unobserved=sum(s.signal == "unknown" for s in p.steps),
                paid=sum(a != "wait" for a in p.actions.values()),
            )
            row["worst_excess_minor"] = max(diff, row.get("worst_excess_minor", diff))
        for baseline, values in deltas.items():
            values.append(costs[baseline]["total_minor"] - costs["v3"]["total_minor"])
    return dict(
        totals={k: dict(v) for k, v in totals.items()},
        mean_savings_interval_sim={k: interval(v) for k, v in deltas.items()},
    )


def study() -> dict[str, object]:
    return dict(
        protocol="supply-reliability-v3",
        release_allowed=False,
        incidents_per_mode=len(SEEDS),
        modes={m: evaluate(m) for m in MODES},
    )


if __name__ == "__main__":
    print(json.dumps(study(), sort_keys=True, indent=2))
