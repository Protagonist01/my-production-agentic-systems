"""Three frozen Supply policies, fresh synthetic histories and serial latency measurements."""

import json
import math
import platform
import random
from collections import Counter
from dataclasses import replace
from datetime import timedelta
from time import perf_counter_ns

from supply_chain.action_contracts import POLICY
from supply_chain.simulator import NOW, Scenario, realized_cost

from supply_adaptive import Observation, Plan, plan
from supply_feedback_delivery import CHANGE, HOURS, Monitor
from supply_reliability_study import REGIONS, feed, incident
from supply_trust import FeedbackPlanner, SourceTrust
from supply_trust_study import Trial

ARMS = ("shipments", "accuracy", "opening")
MODES = {
    "continuous": "timely",
    "quiet": "jitter",
    "local": "jitter",
    "temporary": "selective",
    "widespread": "timely",
    "blackout": "missing",
}
DAYS = 48
PRICES = (0, 1, 5, 10, 20)
REFERENCE = 5
Day = dict[str, Counter[str]]
Timings = dict[str, list[tuple[int, int]]]


def score(world: Scenario, decision: Plan) -> Counter[str]:
    """Evaluate only after planning. Attribute action losses relative to waiting."""
    result = realized_cost(world, decision.actions)
    if result["unsafe"] or result["unresolved"]:
        raise ValueError("unsafe or unresolved decision")
    out = Counter(result)
    targets = {o.shipment_id: o.remaining_hours for o in world.hidden}
    benefit = 0
    for s in world.observed:
        action = decision.actions[s.shipment_id]
        if action == "wait":
            continue
        hours = targets[s.shipment_id]
        saved = (hours[0] - hours[1 if action == "expedite" else 2]) * s.delay_cost_minor_per_hour
        net = saved - (2000 if action == "expedite" else 8000)
        benefit += net
        out.update(interventions=1, harmful=int(net < 0), harm_minor=max(0, -net))
    wait = sum(targets[s.shipment_id][0] * s.delay_cost_minor_per_hour for s in world.observed)
    if wait - benefit != out["total_minor"]:
        raise ValueError("unreconciled intervention cost")
    out.update(
        decisions=1, wait_minor=wait, unchanged_reads=sum(not s.changed for s in decision.steps)
    )
    return out


def run_day(index: int, mode: str, times: Timings) -> Day:
    delivery = MODES[mode]
    initial, _ = feed(210000 + index, "stable", dict.fromkeys(REGIONS, True))
    reports: dict[str, Observation] = {}

    def read(tenant: str, region: str) -> Observation:
        return reports[region]

    trials = {
        arm: Trial(
            Monitor({}),
            FeedbackPlanner(
                {
                    r: SourceTrust(a, penalize_errors=True, cautious_restart=arm == "opening")
                    for r, a in initial.items()
                },
                read,
            ),
        )
        for arm in ARMS[1:]
    }
    totals: Day = {a: Counter() for a in ARMS}
    previous = NOW
    for hour in range(HOURS):
        post = hour >= CHANGE
        now = NOW + timedelta(hours=hour + (9 if post and mode != "continuous" else 0))
        seed = 220000 + index * HOURS + hour
        world, truth = incident(seed)
        facts = tuple(
            s.model_copy(
                update={
                    "observed_at": now - timedelta(minutes=3),
                    "expires_at": now + timedelta(minutes=12),
                }
            )
            for s in world.agent_input()
        )
        _, reports = feed(seed, "stable", truth)
        if post and mode in ("widespread", "local", "temporary"):
            if mode != "temporary" or hour < CHANGE + 6:
                _, other = feed(seed, "noisy" if mode == "temporary" else "sudden_flip", truth)
                for r in (
                    REGIONS
                    if mode == "widespread"
                    else (REGIONS[(index // len(MODES)) % len(REGIONS)],)
                ):
                    reports[r] = other[r]
        reports = {
            r: replace(
                v, observed_at=now - timedelta(minutes=1), expires_at=now + timedelta(minutes=8)
            )
            for r, v in reports.items()
        }
        choices = {}
        offset = (index // len(MODES) + hour) % len(ARMS)
        for arm in ARMS[offset:] + ARMS[:offset]:
            trial = trials.get(arm)
            start = perf_counter_ns()
            if trial is None:
                chosen = plan(facts, POLICY.event_cap_minor, now=now)
            else:
                trial.deliver(now, hour)
                cap = 2 if arm == "opening" and now - previous >= timedelta(hours=8) else 1
                chosen = trial.candidate.assess(
                    facts, POLICY.event_cap_minor, now=now, max_probes=cap
                )
            elapsed = perf_counter_ns() - start
            choices[arm] = chosen
            checks = trial.candidate.checks if trial else ()
            times[arm].append((elapsed, len(checks)))
            row = score(world, chosen)
            row["checks"] = len(checks)
            if post:
                row.update(
                    post_minor=row["total_minor"],
                    post_checks=len(checks),
                    return_minor=row["total_minor"] if hour == CHANGE else 0,
                )
            if trial:
                trial.schedule_checks(now, seed, delivery if post else "timely", truth, chosen)
            totals[arm].update(row)
        if (not post or mode == "continuous") and choices["accuracy"] != choices["opening"]:
            raise ValueError("different decisions without a restart")
        if hour == CHANGE and mode != "continuous" and choices["opening"] != choices["shipments"]:
            raise ValueError("first plan bypassed restart protection")
        previous = now
    for arm, t in trials.items():
        counts = t.finish(set())
        if totals[arm]["checks"] != counts["reads"] + counts["probes"]:
            raise ValueError("unpriced check")
        for k in ("reads", "probes", "wrong_reads", "omitted", "delivered", "in_flight"):
            totals[arm][k] = counts.get(k, 0)
    return totals


def cost(row: Counter[str], price: int, *, post: bool = False) -> int:
    if price < 0:
        raise ValueError("negative price")
    return (row["post_minor"] if post else row["total_minor"]) + 100 * price * row[
        "post_checks" if post else "checks"
    ]


def paired(groups: list[list[Day]], a: str, b: str) -> dict[str, object]:
    """Bootstrap whole histories within each equally represented condition."""
    deltas = [[cost(r[a], REFERENCE) - cost(r[b], REFERENCE) for r in days] for days in groups]
    n = sum(map(len, deltas))
    rng = random.Random(702)
    draws = sorted(
        sum(sum(rng.choices(g, k=len(g))) for g in deltas) / (100 * n) for _ in range(5000)
    )
    return {
        "mean_sim": round(sum(map(sum, deltas)) / (100 * n), 2),
        "interval": [round(draws[i], 2) for i in (124, 4874)],
        "wins": sum(d > 0 for g in deltas for d in g),
        "losses": sum(d < 0 for g in deltas for d in g),
    }


def summarize(groups: list[list[Day]]) -> dict[str, object]:
    out: dict[str, object] = {}
    shipment_total = sum(day["shipments"]["total_minor"] for group in groups for day in group)
    for arm in ARMS:
        total: Counter[str] = Counter()
        for days in groups:
            for day in days:
                total.update(day[arm])
        margin = shipment_total - total["total_minor"]
        out[arm] = {
            **total,
            "cost_sim": {str(p): cost(total, p) / 100 for p in PRICES},
            "post_cost_sim": cost(total, REFERENCE, post=True) / 100,
            "break_even_sim": round(margin / (100 * total["checks"]), 3)
            if total["checks"]
            else None,
        }
    for a, b in (("shipments", "accuracy"), ("shipments", "opening"), ("accuracy", "opening")):
        out[b + "_vs_" + a] = paired(groups, a, b)
    return out


def latency(samples: list[tuple[int, int]]) -> dict[str, float]:
    values = sorted(ns / 1e6 for ns, _ in samples)
    adjusted = sorted(ns / 1e6 + 100 * reads for ns, reads in samples)
    p95 = math.ceil(len(values) * 0.95) - 1
    return {
        "count": len(values),
        "p50_ms": round(values[(len(values) - 1) // 2], 3),
        "p95_ms": round(values[p95], 3),
        "p95_plus_100ms_per_read": round(adjusted[p95], 3),
    }


def evaluate() -> dict[str, object]:
    run_day(999, "quiet", {a: [] for a in ARMS})
    times: Timings = {a: [] for a in ARMS}
    groups: dict[str, list[Day]] = {m: [] for m in MODES}
    for i in range(DAYS):
        for j, m in enumerate(MODES):
            groups[m].append(run_day(i * len(MODES) + j, m, times))
    return {
        "conditions": {m: summarize([rows]) for m, rows in groups.items()},
        "balanced": summarize(list(groups.values())),
        "local": {
            "system": platform.system(),
            "python": platform.python_version(),
            "latency": {a: latency(t) for a, t in times.items()},
        },
    }


if __name__ == "__main__":
    print(json.dumps(evaluate(), sort_keys=True, indent=2))
