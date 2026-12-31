"""Paired 2x2 Supply trust experiment. Run offline with python supply_trust_comparison.py."""

import argparse
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

from supply_reliability_study import interval
from supply_trust_study import POLICIES, RESTART_PAIR, SHOCKS, simulate

DAYS = 24
MODES = (
    "timely",
    "six_hours",
    "half_six_hours",
    "jitter",
    "missing",
    "selective",
    "selective_sample",
)
AUDITS = 120000
INCIDENTS = 125000
Day = dict[tuple[str, str], Counter[str]]


def run_day(index: int, shock: str) -> Day:
    regular = simulate(index, shock, 24, MODES, AUDITS, INCIDENTS)
    gap = simulate(index, shock, 24, ("timely",), AUDITS, INCIDENTS, idle_hours=9)
    regular.update({("gap", p): gap["timely", p] for p in POLICIES})
    return regular


def effect(deltas: list[int]) -> dict[str, object]:
    """Positive means lower cost. Resample complete paired days."""
    return {
        "total_sim": sum(deltas) / 100,
        "mean_day_sim": round(sum(deltas) / len(deltas) / 100, 2),
        "interval": interval(deltas),
        "days_better": sum(x > 0 for x in deltas),
        "days_worse": sum(x < 0 for x in deltas),
    }


def summarize(rows: list[Day], mode: str) -> dict[str, object]:
    totals = {p: Counter[str]() for p in POLICIES}
    interaction = []
    for row in rows:
        original = row[mode, "v1"]
        for policy in POLICIES:
            counts = row[mode, policy]
            for key in ("wait_minor", "previous_minor", "no_reads_minor"):
                if counts[key] != original[key]:
                    raise ValueError("unpaired control")
            totals[policy].update(counts)
        base, accuracy, quiet, both = (row[mode, p]["candidate_minor"] for p in POLICIES)
        interaction.append(accuracy + quiet - base - both)
    result: dict[str, object] = {"interaction": effect(interaction)}
    for policy, counts in totals.items():
        comparisons = ("v1", "accuracy", "quiet") if policy == "both" else ("v1",)
        result[policy] = {
            "counts": {
                key: counts[key]
                for key in (
                    "candidate_minor",
                    "restart_minor",
                    "v1_changed",
                    "v1_wins",
                    "v1_losses",
                    "penalized",
                    "waived",
                    "reads",
                    "wrong_reads",
                    "probes",
                    "independent_requests",
                    "extra_answers",
                    "changed_pauses",
                    "healthy_pauses",
                    "ever_stale",
                    "recovered",
                    "delivered",
                    "in_flight",
                    "omitted",
                )
            },
            "versus": {
                baseline: effect(
                    [
                        row[mode, baseline]["candidate_minor"]
                        - row[mode, policy]["candidate_minor"]
                        for row in rows
                    ]
                )
                for baseline in comparisons
                if baseline != policy
            },
        }
    result["controls_minor"] = {
        k: totals["v1"][k + "_minor"] for k in ("previous", "no_reads", "wait")
    }
    return result


RESTART_DAYS = 32
RESTART_MODES = (*MODES, "twelve_hours")


def restart_day(index: int, shock: str) -> Day:
    paired = simulate(
        index, shock, 24, RESTART_MODES, 150000, 160000, policies=RESTART_PAIR, idle_hours=9
    )
    control = simulate(index, shock, 24, ("timely",), 150000, 160000, policies=RESTART_PAIR)
    paired.update({("continuous", p): control["timely", p] for p in RESTART_PAIR})
    return paired


def restart_summary(rows: list[Day], mode: str) -> dict[str, object]:
    totals = {p: Counter[str]() for p in RESTART_PAIR}
    contrasts: dict[str, list[int]] = {"first": [], "later": [], "total": [], "shipment_only": []}
    for row in rows:
        base, candidate = (row[mode, p] for p in RESTART_PAIR)
        if any(
            base[k] != candidate[k]
            for k in ("post_wait_minor", "post_no_reads_minor", "post_chronological_minor")
        ):
            raise ValueError("unpaired restart control")
        for p in RESTART_PAIR:
            totals[p].update(row[mode, p])
        first = base["first_minor"] - candidate["first_minor"]
        later = base["later_minor"] - candidate["later_minor"]
        if first + later != base["candidate_minor"] - candidate["candidate_minor"]:
            raise ValueError("unaccounted cost before break")
        contrasts["first"].append(first)
        contrasts["later"].append(later)
        contrasts["total"].append(first + later)
        contrasts["shipment_only"].append(
            candidate["post_no_reads_minor"] - candidate["first_minor"] - candidate["later_minor"]
        )
    fields = (
        "first_minor",
        "later_minor",
        "first_probes",
        "post_reads",
        "post_probes",
        "post_wrong",
        "post_changed",
        "post_wins",
        "post_losses",
        "entered",
        "reopened",
        "changed_pauses",
        "healthy_pauses",
        "independent_requests",
        "extra_answers",
        "post_wait_minor",
        "post_no_reads_minor",
        "post_chronological_minor",
    )
    return {
        "improvement": {key: effect(values) for key, values in contrasts.items()},
        "counts": {p: {k: totals[p][k] for k in fields} for p in RESTART_PAIR},
    }


def evaluate(workers: int = 4, *, restart: bool = False) -> dict[str, object]:
    result: dict[str, object] = {}
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for shock in SHOCKS:
            if restart:
                rows = list(pool.map(restart_day, range(RESTART_DAYS), [shock] * RESTART_DAYS))
                result[shock] = {
                    mode: restart_summary(rows, mode) for mode in (*RESTART_MODES, "continuous")
                }
                continue
            rows = list(pool.map(run_day, range(DAYS), [shock] * DAYS))
            result[shock] = {mode: summarize(rows, mode) for mode in (*MODES, "gap")}
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--restart", action="store_true", help="compare restart with accuracy alone"
    )
    print(json.dumps(evaluate(restart=parser.parse_args().restart), sort_keys=True, indent=2))
