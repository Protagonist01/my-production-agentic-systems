"""Fresh paired Supply shadow comparison. No provider, agent access to labels or runtime writes."""

import json
from collections import Counter
from copy import deepcopy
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

# Both switches default off in the original comparison.
POLICIES = ("v1", "accuracy", "quiet", "both")
RESTART_PAIR = ("accuracy", "restart")
PROBE_ARMS = (*RESTART_PAIR, "one", "opening")


@dataclass(frozen=True)
class ProbeDecision:
    seed: int
    cost: int
    plan: Plan
    probes: tuple[str, ...]
    wrong: tuple[str, ...]


@dataclass
class Trial:
    current: Monitor
    candidate: FeedbackPlanner
    pending: list[Verdict] = field(default_factory=list)
    counts: Counter[str] = field(default_factory=Counter)
    stale: set[str] = field(default_factory=set)
    recovered: set[str] = field(default_factory=set)
    restarting: set[str] = field(default_factory=set)
    reopened: set[str] = field(default_factory=set)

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
        self.schedule_checks(now, seed, mode, truth, chosen)

    def schedule_checks(
        self, now: datetime, seed: int, mode: str, truth: dict[str, bool], chosen: Plan
    ) -> None:
        """Schedule only the evidence actually requested by this agent."""
        delivery = "selective" if mode == "selective_sample" else mode
        if len(chosen.steps) + sum(c.probe for c in self.candidate.checks) > 2:
            raise ValueError("read budget exceeded")
        for check in self.candidate.checks:
            report = check.report
            region = report.region
            actual: Signal = "clear" if truth[region] else "congested"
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
    original = simulate(index, shock, hours, modes, 108000, 110000, policies=("v1",))
    return {mode: original[mode, "v1"] for mode in modes}


def simulate(
    index: int,
    shock: str,
    hours: int,
    modes: tuple[str, ...],
    audit_seed: int,
    incident_seed: int,
    *,
    policies: tuple[str, ...] = POLICIES,
    idle_hours: int = 0,
    probe_log: dict[tuple[str, str], list[ProbeDecision]] | None = None,
) -> dict[tuple[str, str], Counter[str]]:
    """Each policy receives only its own checks. Share the exogenous incidents."""
    paired_restart = policies in (RESTART_PAIR, PROBE_ARMS)
    if probe_log is not None and policies != PROBE_ARMS:
        raise ValueError("probe logging requires matched probe arms")
    if not paired_restart and (
        not policies or policies[0] != "v1" or set(policies) - set(POLICIES)
    ):
        raise ValueError("expected v1 first and known policies")
    flipped = {"healthy": set(), "one_region": {REGIONS[index % 3]}, "all_regions": set(REGIONS)}[
        shock
    ]
    initial, _ = feed(audit_seed + index, "stable", dict.fromkeys(REGIONS, True))
    reports: dict[str, Observation] = {}

    def read(tenant: str, region: str) -> Observation:
        return reports[region]

    arms = {
        (mode, policy): Trial(
            Monitor(initial.copy()),
            FeedbackPlanner(
                {
                    k: SourceTrust(
                        v,
                        penalize_errors=paired_restart or policy in ("accuracy", "both"),
                        protect_quiet=policy in ("quiet", "both"),
                        cautious_restart=policy in ("restart", "one", "opening"),
                    )
                    for k, v in initial.items()
                },
                read,
            ),
        )
        for mode in (modes[:1] if policies == PROBE_ARMS else modes)
        for policy in (RESTART_PAIR if policies == PROBE_ARMS else policies)
    }
    for hour in range(hours):
        seed = incident_seed + index * HOURS + hour
        now = NOW + timedelta(hours=hour + (idle_hours if hour >= CHANGE else 0))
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
        shipment_plan = plan(facts, budget, now=now)
        no_reads = checked_cost(world, shipment_plan)
        wait = checked_cost(world, Plan(do_nothing(facts), (), {}))
        cache = {}
        reference: dict[str, tuple[Plan, int]] = {}
        if policies == PROBE_ARMS and hour == CHANGE:
            # Every arm had the same timely warmup. Fork the complete state,
            # including outstanding verdicts, before the first cap difference.
            arms = {
                (m, p): deepcopy(arms[modes[0], "accuracy" if p == "accuracy" else "restart"])
                for m in modes
                for p in policies
            }
        for (mode, policy), trial in arms.items():
            trial.deliver(now, hour)
            # The chronological planner ignores pending checks. Cache only identical
            # effective evidence in this hour, with the same facts and reports.
            history = trial.current.history
            key = tuple(history[r].usable("simulated", r, now) for r in REGIONS)
            if key not in cache:
                cache[key] = ReliablePlanner(history, read).assess(facts, budget, now=now)
            previous = cache[key]
            cap = 1 if policy == "one" or (policy == "opening" and hour > CHANGE) else 2
            decision = trial.candidate.assess(facts, budget, now=now, max_probes=cap)
            before = checked_cost(world, previous)
            after = checked_cost(world, decision)
            if paired_restart:
                if policy == "accuracy":
                    reference[mode] = decision, after
                comparator, cost = reference[mode]
                if hour < CHANGE or idle_hours == 0:
                    if decision != comparator:
                        raise ValueError("policies diverged before restart")
                elif hour == CHANGE and policy != "accuracy":
                    if decision != shipment_plan:
                        raise ValueError("first plan used unverified reports")
                if hour >= CHANGE:
                    for region, h in trial.candidate.health.items():
                        if h.reason == "restarting":
                            trial.restarting.add(region)
                        elif h.evidence is not None and region in trial.restarting:
                            trial.reopened.add(region)
                    trial.counts.update(
                        first_minor=after if hour == CHANGE else 0,
                        first_probes=sum(c.probe for c in trial.candidate.checks)
                        if hour == CHANGE
                        else 0,
                        later_minor=after if hour > CHANGE else 0,
                        post_reads=len(decision.steps),
                        post_wrong=sum(
                            (s.signal == "clear") != truth[s.region] for s in decision.steps
                        ),
                        post_probes=sum(c.probe for c in trial.candidate.checks),
                        post_changed=int(decision.actions != comparator.actions),
                        post_wins=int(after < cost),
                        post_losses=int(after > cost),
                        post_no_reads_minor=no_reads,
                        post_wait_minor=wait,
                        post_chronological_minor=before,
                    )
            elif len(policies) > 1:
                if policy == "v1":
                    reference[mode] = decision, after
                original, cost = reference[mode]
                health = trial.candidate.health.values()
                trial.counts.update(
                    v1_wins=int(after < cost),
                    v1_losses=int(after > cost),
                    v1_changed=int(original.actions != decision.actions),
                    penalized=sum(h.mistakes > 0 for h in health),
                    waived=sum(h.idle_decay_waived for h in health),
                    restart_minor=after if hour == CHANGE else 0,
                )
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
            if paired_restart and hour < CHANGE:
                schedule = "timely"
            trial.schedule(now, seed, schedule, truth, reports, decision, previous)
            if probe_log is not None and hour >= CHANGE:
                probes = tuple(c.report.region for c in trial.candidate.checks if c.probe)
                if len(probes) > cap:
                    raise ValueError("probe limit exceeded")
                wrong = tuple(
                    s.region for s in decision.steps if (s.signal == "clear") != truth[s.region]
                )
                probe_log.setdefault((mode, policy), []).append(
                    ProbeDecision(seed, after, decision, probes, wrong)
                )
    if paired_restart:
        for arm in arms.values():
            arm.counts.update(entered=len(arm.restarting), reopened=len(arm.reopened))
    return {key: t.finish(flipped) for key, t in arms.items()}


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
