"""Replay restart losses or measure the marginal value of verification slots."""

import argparse
import csv
import json
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from supply_feedback_delivery import CHANGE, HOURS
from supply_trust_comparison import RESTART_DAYS, RESTART_MODES, Day, effect, restart_summary
from supply_trust_study import PROBE_ARMS, SHOCKS, ProbeDecision, simulate

FRESH_DAYS = 48
FRESH_MODES = ("jitter", "timely", "selective")
Trace = dict[tuple[str, str], list[ProbeDecision]]
Row = dict[str, str | int | float]


@dataclass
class History:
    counts: Day
    trace: Trace


def replay(index: int, shock: str, fresh: bool) -> History:
    log: Trace = {}
    counts = simulate(
        index,
        shock,
        HOURS,
        FRESH_MODES if fresh else RESTART_MODES,
        170000 if fresh else 150000,
        180000 if fresh else 160000,
        policies=PROBE_ARMS,
        idle_hours=9,
        probe_log=log,
    )
    return History(counts, log)


def audit(history: History, mode: str) -> None:
    paths = [history.trace[mode, p] for p in PROBE_ARMS]
    for arm, path in zip(PROBE_ARMS, paths, strict=True):
        counts = history.counts[mode, arm]
        if (
            len(path) != HOURS - CHANGE
            or sum(x.cost for x in path) != counts["first_minor"] + counts["later_minor"]
            or sum(len(x.probes) for x in path) != counts["post_probes"]
            or sum(len(x.wrong) for x in path) != counts["post_wrong"]
        ):
            raise ValueError("incomplete incident trace")
    for t, (baseline, two, one, opening) in enumerate(zip(*paths, strict=True)):
        if len({x.seed for x in (baseline, two, one, opening)}) != 1:
            raise ValueError("unpaired incidents")
        if len(one.probes) > 1 or (t and len(opening.probes) > 1):
            raise ValueError("second probe leaked to restricted arm")
        if t == 0 and (opening != two or two.plan != one.plan or two.probes[:1] != one.probes):
            raise ValueError("first probe or locked action changed")


def losses(rows: list[History], shock: str, mode: str) -> list[Row]:
    """All losses against accuracy alone, including losses unchanged under one slot."""
    result: list[Row] = []
    for row in rows:
        paths = [row.trace[mode, p] for p in PROBE_ARMS]
        for baseline, two, one, opening in zip(*paths, strict=True):
            if two.cost <= baseline.cost:
                continue
            changes = " ".join(
                f"{k}:{old}>{two.plan.actions[k]}"
                for k, old in baseline.plan.actions.items()
                if old != two.plan.actions[k]
            )
            result.append(
                dict(
                    shock=shock,
                    delivery=mode,
                    seed=two.seed,
                    accuracy_minor=baseline.cost,
                    two_minor=two.cost,
                    one_minor=one.cost,
                    opening_minor=opening.cost,
                    one_wrong=" ".join(one.wrong),
                    two_wrong=" ".join(two.wrong),
                    changed_from_accuracy=changes,
                )
            )
    if len(result) != sum(r.counts[mode, "restart"]["post_losses"] for r in rows):
        raise ValueError("lost incidents missing from replay")
    return result


def compare(rows: list[History], shock: str, mode: str) -> list[Row]:
    result: list[Row] = []
    for before, after in (
        ("one", "restart"),
        ("one", "opening"),
        ("opening", "restart"),
        ("accuracy", "one"),
        ("accuracy", "restart"),
    ):
        sums: Counter[str] = Counter()
        paired = []
        for r in rows:
            delta = 0
            for a, b in zip(r.trace[mode, before], r.trace[mode, after], strict=True):
                change = a.cost - b.cost
                delta += change
                sums.update(
                    wins=int(change > 0),
                    losses=int(change < 0),
                    changed=int(a.plan.actions != b.plan.actions),
                    probes_before=len(a.probes),
                    probes_after=len(b.probes),
                    seconds_before=int(len(a.probes) == 2),
                    seconds_after=int(len(b.probes) == 2),
                    reads_before=len(a.plan.steps),
                    reads_after=len(b.plan.steps),
                    wrong_before=len(a.wrong),
                    wrong_after=len(b.wrong),
                    gross_gain_minor=max(0, change),
                    gross_loss_minor=max(0, -change),
                )
            paired.append(delta)
        summary = effect(paired)
        bounds = summary["interval"]
        assert isinstance(bounds, list)
        result.append(
            dict(
                shock=shock,
                delivery=mode,
                baseline=before,
                candidate=after,
                histories=len(rows),
                total_sim=sum(paired) / 100,
                mean_sim=round(sum(paired) / 100 / len(rows), 2),
                low=bounds[0],
                high=bounds[1],
                better=sum(d > 0 for d in paired),
                worse=sum(d < 0 for d in paired),
                **sums,
            )
        )
    return result


def evaluate(fresh: bool, show_losses: bool = False) -> list[Row]:
    if fresh and show_losses:
        raise ValueError("loss audit uses only the exposed cohort")
    prior = {} if fresh else json.loads(Path("docs/data/supply-restart-v1.json").read_bytes())
    n = FRESH_DAYS if fresh else RESTART_DAYS
    records: list[Row] = []
    with ProcessPoolExecutor(max_workers=4) as pool:
        for shock in SHOCKS:
            rows = list(pool.map(replay, range(n), [shock] * n, [fresh] * n))
            for mode in FRESH_MODES if fresh else RESTART_MODES:
                for row in rows:
                    audit(row, mode)
                if (
                    not fresh
                    and restart_summary([r.counts for r in rows], mode) != prior[shock][mode]
                ):
                    raise ValueError("frozen restart results did not reproduce")
                records.extend((losses if show_losses else compare)(rows, shock, mode))
    return records


def loss_summary(records: list[Row]) -> list[Row]:
    """Publish counts only. Keep incident-level traces in the local CSV."""
    groups: dict[tuple[str, str], Counter[str]] = {}
    seen = set()
    for row in records:
        key = str(row["shock"]), str(row["delivery"])
        identity = (*key, int(row["seed"]))
        original, one, two = (int(row[k + "_minor"]) for k in ("accuracy", "one", "two"))
        if identity in seen or two <= original or not row["changed_from_accuracy"]:
            raise ValueError("invalid or repeated loss")
        seen.add(identity)
        counts = groups.setdefault(key, Counter())
        counts.update(
            removed=int(one <= original),
            reduced=int(original < one < two),
            unchanged=int(one == two),
            worse=int(one > two),
        )
    return [dict(shock=s, delivery=m, **c) for (s, m), c in sorted(groups.items())]


def aggregate_json(report: str, records: list[Row]) -> str:
    rows = loss_summary(records) if report == "losses" else records
    return "[\n" + ",\n".join(json.dumps(r, sort_keys=True) for r in rows) + "\n]"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", choices=("losses", "replay", "fresh"))
    parser.add_argument(
        "--aggregate", action="store_true", help="emit aggregate JSON for documentation"
    )
    args = parser.parse_args()
    choice = args.report
    records = evaluate(choice == "fresh", choice == "losses")
    if args.aggregate:
        print(aggregate_json(choice, records))
        raise SystemExit(0)
    writer = csv.DictWriter(sys.stdout, fieldnames=list(records[0]), lineterminator=chr(10))
    writer.writeheader()
    writer.writerows(records)
