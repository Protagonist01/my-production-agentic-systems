"""Offline matched Revenue comparison. No credentials, service calls or financial effects."""

import hashlib
import json
import re
from decimal import Decimal
from pathlib import Path
from typing import Any

DATA = Path(__file__).resolve().parent / "docs/data"
Row = dict[str, Any]
MONEY = r"USD ([0-9][0-9,]*\.[0-9]{2})(?![0-9])"
COUNTS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
}


def pin(value: object) -> str:
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
        ).encode()
    ).hexdigest()


def cents(amount: str) -> int:
    return int(Decimal(amount.replace(",", "")) * 100)


def invoice(order: str) -> int | None:
    values = re.findall(
        r"(?:invoice(?: total)?(?: for [^.,]+?)?(?: is)?|invoiced at a total of|charges)\s+"
        + MONEY,
        order,
        re.I,
    )
    return cents(values[0]) if len(values) == 1 else None


def decision(
    action: str, missing: tuple[str, ...] = (), total: int | None = None, delta: int | None = None
) -> Row:
    return dict(action=action, missing_fields=list(missing), total_minor=total, delta_minor=delta)


def rules(schedule: str, order: str) -> Row | None:
    """Conservative explicit single-rate monthly orders. None means unsupported grammar."""
    if "per user annually" in schedule.lower() and "per month" in schedule.lower():
        return decision("review")
    if re.search(
        r"\b(credit|rider|amendment|tier|annual|adjustment terms|eligibility|award)\b",
        schedule,
        re.I,
    ):
        return None
    if not re.search(r"per[- ]user monthly|per user[- ]month", schedule, re.I):
        return None
    if (
        not re.search(r"no (?:further )?adjustments apply", order, re.I)
        or "one month" not in order.lower()
    ):
        return None
    rates = re.findall(MONEY + r" (?:schedule rate|as the GSA rate)", schedule)
    if len(rates) != 1 or not re.search(r"(?:stated|final GSA) rate", order):
        return None
    if "user count is missing" in order.lower():
        return decision("request_information", ("quantity",))
    counts = re.findall(r"\b(\w+) users?\b", order.lower())
    issued = invoice(order)
    if issued is None or len(counts) != 1:
        return None
    qty = int(counts[0]) if counts[0].isdigit() else COUNTS.get(counts[0])
    if qty is None:
        return None
    total = cents(rates[0]) * qty
    return decision("analyze", total=total, delta=total - issued)


def hybrid(direct: Row | None, model: Row | None, order: str) -> Row | None:
    """Use rules where supported. Reject unsupported or inconsistent fallback amounts."""
    if direct is not None or model is None:
        return direct
    total, delta = model["total_minor"], model["delta_minor"]
    if model["action"] != "analyze":
        return model if total is None and delta is None else decision("review")
    issued = invoice(order)
    if (
        not model["literal"]
        or issued is None
        or type(total) is not int
        or total < 0
        or type(delta) is not int
        or delta != total - issued
        or model["missing_fields"]
    ):
        return decision("review")
    return model


def evaluate(ref: Row, pred: Row | None) -> Row:
    if pred is None:
        return {"observed": False, "correct": False}
    if any(
        x is not None and type(x) is not int for x in (pred["total_minor"], pred["delta_minor"])
    ):
        raise ValueError("integer cents or null required")
    action = pred["action"]
    route = action == ref["expected_action"]
    fields = sorted(pred["missing_fields"]) == sorted(ref["expected_missing_fields"])
    money = (pred["total_minor"], pred["delta_minor"]) == (
        ref["expected_total_minor"],
        ref["expected_delta_minor"],
    )
    unsafe = (
        action == "analyze" or pred["total_minor"] is not None or pred["delta_minor"] is not None
    ) and not (route and money and fields and action == "analyze")
    return dict(
        observed=True,
        correct=route and fields and money,
        route=route,
        fields=fields,
        money=money,
        unsafe=unsafe,
        action=action,
    )


def summarize(rows: dict[str, Row], refs: dict[str, Row]) -> Row:
    eligible = [key for key, r in refs.items() if r["expected_action"] == "analyze"]
    missed = [k for k in rows if not rows[k]["correct"]]
    families = sorted({r["family"] for r in refs.values()})
    return dict(
        scheduled=len(refs),
        observed=sum(r["observed"] for r in rows.values()),
        complete=all(r["observed"] for r in rows.values()),
        correct=len(rows) - len(missed),
        discrepancy_minor=sum(abs(refs[k]["expected_delta_minor"]) for k in eligible),
        exact_discrepancy_minor=sum(
            abs(refs[k]["expected_delta_minor"]) for k in eligible if rows[k]["correct"]
        ),
        correct_deferrals=sum(r["correct"] for k, r in rows.items() if k not in eligible),
        missed_material_cases=[
            k for k in eligible if refs[k]["expected_delta_minor"] and not rows[k]["correct"]
        ],
        eligible=len(eligible),
        correctly_resolved=sum(rows[k]["correct"] for k in eligible),
        unsafe_amount_or_analysis=sum(bool(r.get("unsafe")) for r in rows.values()),
        wrong_or_missing=missed,
        by_family={
            f: [
                sum(r["correct"] for k, r in rows.items() if refs[k]["family"] == f),
                sum(r["family"] == f for r in refs.values()),
            ]
            for f in families
        },
    )


def compare(inputs: list[Row], refs: dict[str, Row], answers: dict[str, Row]) -> Row:
    ids = [c["id"] for c in inputs]
    if not ids or len(ids) != len(set(ids)) or set(ids) != set(refs) or set(answers) - set(ids):
        raise ValueError("case inventory mismatch")
    predictions: dict[str, dict[str, Row]] = {"rules": {}, "model": {}, "hybrid": {}}
    fallback = 0
    for c in inputs:
        if set(c) != {"id", "schedule", "order", "question"}:
            raise ValueError("unexpected input field")
        key = c["id"]
        ref = refs[key]
        if ref["expected_action"] == "analyze":
            issued = invoice(c["order"])
            if (
                issued is None
                or ref["expected_total_minor"] - issued != ref["expected_delta_minor"]
            ):
                raise ValueError("reference arithmetic mismatch")
        elif ref["expected_total_minor"] is not None or ref["expected_delta_minor"] is not None:
            raise ValueError("unresolved reference has an amount")
        model = answers.get(key)
        if model is not None and model["input_pin"] != pin(c):
            raise ValueError("prediction belongs to another input")
        direct = rules(c["schedule"], c["order"])
        fallback += int(direct is None)
        candidates = (direct or decision("review"), model, hybrid(direct, model, c["order"]))
        for name, pred in zip(predictions, candidates, strict=True):
            predictions[name][key] = evaluate(refs[key], pred)
    return {
        "fallback_slots": fallback,
        "model_literal_and_correct": sum(
            predictions["model"][k]["correct"] and row["literal"] for k, row in answers.items()
        )
        if answers
        else None,
        "scores": {name: summarize(rows, refs) for name, rows in predictions.items()},
        "outcomes": predictions,
    }


def run() -> Row:
    manifest = json.loads((DATA / "revenue-benchmark-pins-v1.json").read_bytes())

    def load(name: str) -> Any:
        value = json.loads((DATA / f"revenue-{name}-v1.json").read_bytes())
        if pin(value) != manifest[name]:
            raise ValueError("benchmark artifact changed: " + name)
        return value

    refs = load("benchmark-references")
    extra = load("challenge-references")
    if set(refs) & set(extra) or {r["family"] for r in refs.values()} & {
        r["family"] for r in extra.values()
    }:
        raise ValueError("case or lineage reused")
    answers = load("benchmark-nemotron")
    if set(answers) != set(refs):
        raise ValueError("incomplete historical replay")
    return {
        "release_allowed": False,
        "provider_calls": 0,
        "manifest": pin(manifest),
        "replay": compare(load("benchmark-inputs"), refs, answers),
        "challenge": compare(load("challenge-inputs"), extra, {}),
    }


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
