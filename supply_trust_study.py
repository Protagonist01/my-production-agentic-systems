"""Fresh paired Supply shadow comparison. No provider, agent access to labels or runtime writes."""

import json
from collections import Counter
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta

from supply_chain.action_contracts import POLICY
from supply_chain.simulator import NOW, do_nothing

from supply_adaptive import Observation, Plan, Signal, plan
from supply_feedback_delivery import CHANGE, HOURS, Monitor, Verdict, checked_cost, delay
from supply_reliability import ReliablePlanner
from supply_reliability_study import REGIONS, feed, incident, interval
from supply_trust import FeedbackPlanner, SourceTrust

STREAMS = range(24)
SHOCKS = ("healthy", "one_region", "all_regions")
MODES = (
    "timely",
    "six_hours",
    "jitter",
    "half_six_hours",
    "missing",
    "blackout",
    "selective",
    "selective_sample",
)


@dataclass
class Trial:
    current: Monitor
    candidate: FeedbackPlanner
    pending: list[Verdict] = field(default_factory=list)
    counts: Counter[str] = field(default_factory=Counter)
    stale: set[str] = field(default_factory=set)
    recovered: set[str] = field(default_factory=set)

    def deliver(self, now: datetime, hour: int) -> None:
        self.current.deliver(now, hour)
        self.pending.sort(key=lambda item: item.due)
        while self.pending and self.pending[0].due < now:
            item = self.pending.pop(0)
            state = self.candidate.sources[item.report.region]
            if (
                state.newest_verified is not None
                and state.newest_verified > item.report.observed_at
            ):
                self.counts["late_accepted"] += 1
            if not state.verify(item.report, item.actual, received=item.due):
                raise ValueError("unexpected duplicate")
            self.counts["delivered"] += 1

    def schedule(
        self,
        now: datetime,
        seed: int,
        mode: str,
        truth: dict[str, bool],
        reports: dict[str, Observation],
        chosen: Plan,
        previous: Plan,
    ) -> None:
        delivery = "selective" if mode == "selective_sample" else mode
        for step in previous.steps:
            actual: Signal = "clear" if truth[step.region] else "congested"
            report = reports[step.region]
            if report.signal != step.signal:
                raise ValueError("different simulated input")
            self.current.schedule(delivery, seed, now, report, actual)
        if len(chosen.steps) + sum(c.probe for c in self.candidate.checks) > 2:
            raise ValueError("read budget exceeded")
        for check in self.candidate.checks:
            report = check.report
            region = report.region
            actual = "clear" if truth[region] else "congested"
            correct = report.signal == actual
            self.counts["probes" if check.probe else "reads"] += 1
            if not check.probe and not correct:
                self.counts["wrong_reads"] += 1
            lag = delay(delivery, seed, region, correct)
            if mode == "selective_sample" and check.sample:
                self.counts["independent_requests"] += 1
                if lag is None:
                    self.counts["extra_answers"] += 1
                lag = timedelta(minutes=30)
            if lag is None:
                self.counts["omitted"] += 1
            else:
                self.pending.append(Verdict(now + lag, report, actual))
        for region, health in self.candidate.health.items():
            self.counts[health.reason] += 1
            if health.reason == "stale":
                self.stale.add(region)
            if region in self.stale and health.evidence is not None:
                self.recovered.add(region)

    def finish(self, flipped: set[str]) -> Counter[str]:
        previous = Counter(self.current.finish())
        out = self.counts.copy()
        out["in_flight"] = len(self.pending)
        if out["reads"] + out["probes"] != out["delivered"] + out["omitted"] + len(self.pending):
            raise ValueError("unaccounted check")
        out["previous_wrong_reads"] = previous["wrong"]
        out["previous_reads"] = previous["correct"] + previous["wrong"]
        out["previous_dropped"] = previous["out_of_order"]
        out["ever_stale"] = len(self.stale)
        out["recovered"] = len(self.recovered)
        for region, state in self.candidate.sources.items():
            group = "changed" if region in flipped else "healthy"
            out[group + "_pauses"] += int(state.paused)
            out["previous_" + group + "_pauses"] += int(region in self.current.pauses)
        return out


def stream(
    index: int, shock: str, *, hours: int = HOURS, modes: tuple[str, ...] = MODES
) -> dict[str, Counter[str]]:
    flipped = {"healthy": set(), "one_region": {REGIONS[index % 3]}, "all_regions": set(REGIONS)}[
        shock
    ]
    initial, _ = feed(108000 + index, "stable", dict.fromkeys(REGIONS, True))
    reports: dict[str, Observation] = {}

    def read(tenant: str, region: str) -> Observation:
        return reports[region]

    arms = {
        mode: Trial(
            Monitor(initial.copy()),
            FeedbackPlanner({k: SourceTrust(v) for k, v in initial.items()}, read),
        )
        for mode in modes
    }
    for hour in range(hours):
        seed = 110000 + index * HOURS + hour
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
        _, normal = feed(seed, "stable", truth)
        _, inverted = feed(seed, "sudden_flip", truth)
        reports = {
            r: replace(
                inverted[r] if hour >= CHANGE and r in flipped else normal[r],
                observed_at=now - timedelta(minutes=1),
                expires_at=now + timedelta(minutes=8),
            )
            for r in REGIONS
        }
        budget = POLICY.event_cap_minor
        no_reads = checked_cost(world, plan(facts, budget, now=now))
        wait = checked_cost(world, Plan(do_nothing(facts), (), {}))
        cache = {}
        for mode, trial in arms.items():
            trial.deliver(now, hour)
            # The chronological planner ignores pending checks. Cache only identical
            # effective evidence in this hour, with the same facts and reports.
            history = trial.current.history
            key = tuple(history[r].usable("simulated", r, now) for r in REGIONS)
            if key not in cache:
                cache[key] = ReliablePlanner(history, read).assess(facts, budget, now=now)
            previous = cache[key]
            decision = trial.candidate.assess(facts, budget, now=now)
            before = checked_cost(world, previous)
            after = checked_cost(world, decision)
            trial.counts.update(
                previous_minor=before,
                candidate_minor=after,
                no_reads_minor=no_reads,
                wait_minor=wait,
                changed_plans=int(previous.actions != decision.actions),
                wins=int(after < before),
                losses=int(after > before),
            )
            trial.counts["loss_minor"] += max(0, after - before)
            trial.counts["gain_minor"] += max(0, before - after)
            schedule = ("missing" if hour < 12 else "timely") if mode == "blackout" else mode
            trial.schedule(now, seed, schedule, truth, reports, decision, previous)
    return {mode: t.finish(flipped) for mode, t in arms.items()}


def evaluate(shock: str) -> dict[str, object]:
    rows = [stream(i, shock) for i in STREAMS]
    result: dict[str, object] = {}
    for mode in MODES:
        totals: Counter[str] = Counter()
        for row in rows:
            totals.update(row[mode])
        comparisons: dict[str, object] = {}
        for baseline in ("previous", "no_reads", "wait", "unsampled"):
            if baseline == "unsampled" and mode != "selective_sample":
                continue
            deltas = [
                (
                    row["selective"]["candidate_minor"]
                    if baseline == "unsampled"
                    else row[mode][baseline + "_minor"]
                )
                - row[mode]["candidate_minor"]
                for row in rows
            ]
            comparisons[baseline] = dict(
                net_sim=round(sum(deltas) / 100, 2),
                mean_sim=round(sum(deltas) / 100 / len(rows), 2),
                interval=interval(deltas),
                streams_better=sum(d > 0 for d in deltas),
                streams_worse=sum(d < 0 for d in deltas),
            )
        result[mode] = {"totals": dict(totals), "improvement": comparisons}
    return result


if __name__ == "__main__":
    print(json.dumps({shock: evaluate(shock) for shock in SHOCKS}, sort_keys=True, indent=2))
