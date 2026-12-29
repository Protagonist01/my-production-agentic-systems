"""Follow-up on separate, chronological incident streams. No live feed or effects."""

import json
from collections import Counter
from dataclasses import replace
from datetime import timedelta

from supply_chain.action_contracts import POLICY
from supply_chain.simulator import NOW, do_nothing, realized_cost

from supply_adaptive import Observation, plan
from supply_reliability import ReliablePlanner
from supply_reliability_study import feed, incident, interval

STREAMS = range(24)
LENGTH = 20


def stream(index: int, reverse: bool) -> dict[str, int]:
    totals: Counter[str] = Counter()
    initial, _ = feed(77000 + index, "stable", dict.fromkeys(("north", "east", "west"), True))
    history = initial.copy()
    for n in range(LENGTH):
        seed = 78000 + index * LENGTH + n
        now = NOW + timedelta(hours=n)
        world, truth = incident(seed)
        facts = tuple(
            f.model_copy(
                update={
                    "observed_at": now - timedelta(minutes=3),
                    "expires_at": now + timedelta(minutes=12),
                }
            )
            for f in world.agent_input()
        )
        _, signals = feed(seed, "sudden_flip" if reverse and n >= 5 else "stable", truth)
        reports = {
            k: replace(
                v, observed_at=now - timedelta(minutes=1), expires_at=now + timedelta(minutes=8)
            )
            for k, v in signals.items()
        }

        def read(tenant: str, region: str, source: dict[str, Observation] = reports) -> Observation:
            return source[region]

        limit = POLICY.event_cap_minor
        observed = ReliablePlanner(history, read, False).assess(facts, limit, now=now)
        fixed = ReliablePlanner(initial, read, False).assess(facts, limit, now=now)
        # The v3 outcome scorer uses its own scenario clock. IDs, pricing and
        # capacity are identical to the rebased, current-hour planning facts.
        choices = {
            "wait": do_nothing(facts),
            "no_reads": plan(facts, limit, now=now).actions,
            "v2": plan(facts, limit, now=now, read=read).actions,
            "weighted": fixed.actions,
            "monitored": observed.actions,
        }
        for name, actions in choices.items():
            cost = realized_cost(world, actions)
            if cost["unsafe"] or cost["unresolved"]:
                raise ValueError("unsafe or incomplete stream")
            totals[name] += cost["total_minor"]
        totals.update(reads=len(observed.steps), static_reads=len(fixed.steps))
        # Verification is available only after decisions, for the queried sources.
        for step in observed.steps:
            region = step.region
            history[region] = history[region].verified(
                reports[region],
                "clear" if truth[region] else "congested",
                checked_at=now + timedelta(minutes=30),
            )
            if history[region].paused:
                totals["paused"] += 1
                totals["paused_before_change"] += int(n < 5)
    return dict(totals)


def follow_up() -> dict[str, object]:
    result = {}
    for name, reverse in (("stable", False), ("reversal", True)):
        rows = [stream(i, reverse) for i in STREAMS]
        totals: Counter[str] = Counter()
        for row in rows:
            totals.update(row)
        result[name] = dict(
            totals=dict(totals),
            mean_savings_per_stream_sim=interval([r["weighted"] - r["monitored"] for r in rows]),
            streams_improved=sum(r["monitored"] < r["weighted"] for r in rows),
            streams_worse=sum(r["monitored"] > r["weighted"] for r in rows),
        )
    return dict(streams=len(STREAMS), length=LENGTH, release_allowed=False, scenarios=result)


if __name__ == "__main__":
    print(json.dumps(follow_up(), sort_keys=True, indent=2))
