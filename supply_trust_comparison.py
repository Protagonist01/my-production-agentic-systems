"""Paired 2x2 Supply trust experiment. Run offline with python supply_trust_comparison.py."""

import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

from supply_reliability_study import interval
from supply_trust_study import POLICIES, SHOCKS, simulate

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


def evaluate(workers: int = 4) -> dict[str, object]:
    result: dict[str, object] = {}
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for shock in SHOCKS:
            rows = list(pool.map(run_day, range(DAYS), [shock] * DAYS))
            result[shock] = {mode: summarize(rows, mode) for mode in (*MODES, "gap")}
    return result


if __name__ == "__main__":
    print(json.dumps(evaluate(), sort_keys=True, indent=2))
