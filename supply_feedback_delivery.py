"""Paired offline stress test of the existing chronological Supply audit."""

import json
import random
from collections import Counter
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from statistics import median

from supply_chain.action_contracts import POLICY
from supply_chain.simulator import NOW, Scenario, do_nothing, realized_cost

from supply_adaptive import Observation, Plan, Signal, plan
from supply_reliability import Audit, ReliablePlanner
from supply_reliability_study import REGIONS, feed, incident, interval

STREAMS = range(32)
HOURS = 24
CHANGE = 6
MODES = (
    "timely",
    "six_hours",
    "twelve_hours",
    "jitter",
    "half",
    "half_six_hours",
    "selective",
    "missing",
)


def delay(mode: str, seed: int, region: str, correct: bool) -> timedelta | None:
    """Delivery is an evaluator decision, made only after the agent acts."""
    draw = random.Random(f"supply-delivery-v1:{seed}:{region}").random()
    if mode in ("random_82", "random_18"):
        return timedelta(minutes=30) if draw < (0.82 if mode == "random_82" else 0.18) else None
    if mode not in MODES:
        raise ValueError("unknown delivery arm")
    if (
        mode == "missing"
        or (mode in ("half", "half_six_hours") and draw >= 0.5)
        or (mode == "selective" and draw >= (0.9 if correct else 0.1))
    ):
        return None
    if mode == "jitter":
        return timedelta(minutes=(30, 150, 390)[int(3 * draw)])
    return timedelta(
        minutes={"six_hours": 330, "half_six_hours": 330, "twelve_hours": 690}.get(mode, 30)
    )


@dataclass(frozen=True)
class Verdict:
    due: datetime
    report: Observation
    actual: Signal


@dataclass
class Monitor:
    history: dict[str, Audit]
    pending: list[Verdict] = field(default_factory=list)
    counts: Counter[str] = field(default_factory=Counter)
    pauses: dict[str, int] = field(default_factory=dict)

    def deliver(self, now: datetime, hour: int) -> None:
        self.pending.sort(key=lambda v: v.due)
        while self.pending and self.pending[0].due < now:
            item = self.pending.pop(0)
            report = item.report
            region = report.region
            current = self.history[region]
            if current.paused:
                self.counts["after_pause"] += 1
                continue
            try:
                updated = current.verified(report, item.actual, checked_at=item.due)
            except ValueError:
                # The existing audit refuses older reports or coincident check times.
                if (
                    current.last_report is None
                    or current.last_check is None
                    or (report.observed_at > current.last_report and item.due > current.last_check)
                    or (report.tenant, report.source) != (current.tenant, current.source)
                ):
                    raise
                self.counts["out_of_order"] += 1
                continue
            self.history[region] = updated
            self.counts[
                "accepted_correct" if report.signal == item.actual else "accepted_wrong"
            ] += 1
            if updated.paused:
                self.pauses[region] = hour
                if hour > CHANGE and report.observed_at < NOW + timedelta(hours=CHANGE, minutes=-1):
                    self.counts["delayed_pre_change_pauses"] += 1

    def schedule(
        self, mode: str, seed: int, now: datetime, report: Observation, actual: Signal
    ) -> None:
        correct = report.signal == actual
        self.counts["correct" if correct else "wrong"] += 1
        lag = delay(mode, seed, report.region, correct)
        if lag is None:
            self.counts["omitted"] += 1
        else:
            self.pending.append(Verdict(now + lag, report, actual))

    def finish(self) -> dict[str, int]:
        counts = self.counts.copy()
        counts["in_flight"] = len(self.pending)
        if counts["correct"] + counts["wrong"] != sum(
            counts[k]
            for k in (
                "accepted_correct",
                "accepted_wrong",
                "out_of_order",
                "after_pause",
                "omitted",
                "in_flight",
            )
        ):
            raise ValueError("unaccounted report")
        return dict(counts)


def checked_cost(world: Scenario, decision: Plan) -> int:
    result = realized_cost(world, decision.actions)
    if result["unsafe"] or result["unresolved"]:
        raise ValueError("unsafe or unresolved plan")
    return result["total_minor"]


def stream(
    index: int, reverse: bool, *, reuse: bool = True, modes: tuple[str, ...] = MODES
) -> dict[str, Monitor]:
    initial, _ = feed(91000 + index, "stable", dict.fromkeys(REGIONS, True))
    arms = {mode: Monitor(initial.copy()) for mode in modes}
    for hour in range(HOURS):
        seed = 92000 + index * HOURS + hour
        now = NOW + timedelta(hours=hour)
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
        _, observations = feed(
            seed, "sudden_flip" if reverse and hour >= CHANGE else "stable", truth
        )
        reports = {
            k: replace(
                v, observed_at=now - timedelta(minutes=1), expires_at=now + timedelta(minutes=8)
            )
            for k, v in observations.items()
        }

        def read(tenant: str, region: str, source: dict[str, Observation] = reports) -> Observation:
            return source[region]

        budget = POLICY.event_cap_minor
        no_reads = checked_cost(world, plan(facts, budget, now=now))
        waiting = checked_cost(world, Plan(do_nothing(facts), (), {}))
        static = ReliablePlanner(initial, read).assess(facts, budget, now=now)
        # Reuse only within this incident. Effective evidence includes both
        # conditional weights and source identity. All other inputs are identical.
        cache = {}
        for name, arm in arms.items():
            mode = name
            if name == "coverage_control":
                mode = "random_18" if reverse and hour >= CHANGE else "random_82"
            arm.deliver(now, hour)
            key = tuple(arm.history[r].usable("simulated", r, now) for r in REGIONS)
            if not reuse or key not in cache:
                cache[key] = ReliablePlanner(arm.history, read).assess(facts, budget, now=now)
            chosen = cache[key]
            if mode == "missing" and chosen != static:
                raise ValueError("missing feedback changed static decisions")
            cost = checked_cost(world, chosen)
            arm.counts.update(total_minor=cost, no_reads_minor=no_reads, wait_minor=waiting)
            if hour >= CHANGE:
                arm.counts["post_minor"] += cost
            for step in chosen.steps:
                actual: Signal = "clear" if truth[step.region] else "congested"
                if hour >= CHANGE and step.signal != actual:
                    arm.counts["post_wrong"] += 1
                arm.schedule(mode, seed, now, reports[step.region], actual)
    return arms


def summarize(rows: list[dict[str, Monitor]], reverse: bool) -> dict[str, object]:
    result: dict[str, object] = {}
    for mode in MODES:
        totals: Counter[str] = Counter()
        excess = []
        pauses: list[int] = []
        for row in rows:
            arm = row[mode]
            totals.update(arm.finish())
            pauses.extend(arm.pauses.values())
            excess.append(arm.counts["post_minor"] - row["timely"].counts["post_minor"])
        before = sum(h <= CHANGE for h in pauses)
        detected = [h - CHANGE for h in pauses if h > CHANGE]
        earlier = (
            totals["total_minor"]
            - sum(r["timely"].counts["total_minor"] for r in rows)
            - sum(excess)
        )
        result[mode] = dict(
            totals=dict(totals),
            post_extra_minor=sum(excess),
            pre_extra_minor=earlier,
            mean_post_extra_interval_sim=interval(excess),
            worst_post_extra_minor=max(excess),
            post_costlier_streams=sum(d > 0 for d in excess),
            false_pauses=before if reverse else len(pauses),
            active_at_reversal=len(rows) * len(REGIONS) - before if reverse else None,
            detected=len(detected) if reverse else None,
            median_hours_detected_only=median(detected) if reverse and detected else None,
        )
    return result


def study() -> dict[str, object]:
    return dict(
        protocol="supply-delivery-v1",
        release_allowed=False,
        streams=len(STREAMS),
        hours=HOURS,
        change_hour=CHANGE,
        stable=summarize([stream(i, False) for i in STREAMS], False),
        reversal=summarize([stream(i, True) for i in STREAMS], True),
    )


def selection_check() -> dict[str, object]:
    """Exploratory reversal control with equal expected, not realized, availability."""
    names = ("selective", "coverage_control")
    rows = [stream(i, True, modes=names) for i in STREAMS]
    totals = {}
    for name in names:
        counts: Counter[str] = Counter()
        for row in rows:
            counts.update(row[name].finish())
            counts["detected"] += sum(h > CHANGE for h in row[name].pauses.values())
            counts["pre_pauses"] += sum(h <= CHANGE for h in row[name].pauses.values())
        totals[name] = dict(counts)
    gaps = [
        r["selective"].counts["post_minor"] - r["coverage_control"].counts["post_minor"]
        for r in rows
    ]
    return dict(
        exploratory=True,
        release_allowed=False,
        totals=totals,
        post_extra_minor=sum(gaps),
        mean_post_extra_interval_sim=interval(gaps),
    )


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selection-check", action="store_true")
    result = selection_check() if parser.parse_args().selection_check else study()
    print(json.dumps(result, sort_keys=True, indent=2))
