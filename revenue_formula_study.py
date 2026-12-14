"""Frozen complex-terms benchmark. Separate receipts for twelve public cases."""

import hashlib
import json
import sqlite3
import time
from contextlib import closing
from pathlib import Path

import httpx

from revenue_benchmark import DATA, Row, evaluate, pin, summarize
from revenue_demo_model import MODEL
from revenue_formula import Formula, check, independent, propose
from revenue_obligations import Packet
from revenue_resilient import classify
from revenue_value_study import load
from revenue_value_study import plan as verify_v8

FREEZE = "35a3e6c0f26203231fd24e2239988ef342ff447e6b25a454e8e4f64054c13b73"


def plan() -> list[Row]:
    verify_v8()
    freeze = json.loads((DATA / "revenue-formula-freeze-v9.json").read_bytes())
    if pin(freeze) != FREEZE:
        raise ValueError("changed freeze")
    code = Path(__file__).with_name("revenue_formula.py").read_text(encoding="utf8")
    if hashlib.sha256(code.encode()).hexdigest() != freeze["candidate"]:
        raise ValueError("changed formula verifier")
    calls = [propose(Packet.model_validate(c["packet"])) for c in load("inputs")]
    if len(calls) != 12 or pin(calls) != freeze["requests"]:
        raise ValueError("changed requests")
    return calls


def decode(body: Row) -> Formula:
    usage = body["usage"]
    if (
        body.get("error")
        or body["model"] not in (MODEL, MODEL.removesuffix(":free"))
        or body["provider"].casefold() != "nvidia"
        or type(usage.get("cost")) not in (float, int)
        or usage["cost"] != 0
        or usage.get("completion_tokens_details", {}).get("reasoning_tokens") != 0
    ):
        raise ValueError("route or cost unverified")
    (choice,) = body["choices"]
    message = choice["message"]
    if choice["finish_reason"] != "stop" or message.get("refusal") or message.get("tool_calls"):
        raise ValueError("incomplete")
    return Formula.model_validate_json(message["content"])


def execute(db: sqlite3.Connection, client: httpx.Client, key: str) -> Row:
    calls = plan()
    with db:
        db.execute("""CREATE TABLE IF NOT EXISTS revenue_formula_v9 (
            slot INTEGER PRIMARY KEY CHECK(slot BETWEEN 1 AND 12),
            digest TEXT NOT NULL UNIQUE, receipt TEXT)""")
    saved = db.execute("SELECT * FROM revenue_formula_v9 ORDER BY slot").fetchall()
    records = {}
    cases = load("inputs")
    for index, (slot, digest, receipt) in enumerate(saved):
        if slot != index + 1 or digest != pin(calls[index]) or receipt is None:
            raise ValueError("inspect interrupted reservation")
        records[cases[index]["id"]] = json.loads(receipt)
    if len(saved) < 12 and saved and "answer" not in list(records.values())[-1]:
        raise ValueError("stopped after provider failure")
    for i in range(len(saved), 12):
        payload = calls[i]
        digest = pin(payload)
        with db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("INSERT INTO revenue_formula_v9 VALUES(?,?,NULL)", (i + 1, digest))
        row: Row = {"request_pin": digest}
        start = time.monotonic()
        try:
            response = client.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers={"Authorization": "Bearer " + key},
                json=payload,
            )
            row["http"] = response.status_code
            if response.status_code == 200:
                body = response.json()
                row.update(answer=decode(body).model_dump(), cost=0, response_pin=pin(body))
            else:
                row["failure"] = "http"
        except (httpx.HTTPError, ValueError, TypeError, AttributeError, KeyError) as err:
            row["failure"] = type(err).__name__
        row["seconds"] = round(time.monotonic() - start, 3)
        with db:
            db.execute(
                "UPDATE revenue_formula_v9 SET receipt=? WHERE slot=? AND receipt IS NULL",
                (json.dumps(row), i + 1),
            )
        records[cases[i]["id"]] = row
        print(i + 1, row.get("http"), row.get("failure", "verified"), flush=True)
        if "failure" in row:
            break
        if i < 11:
            time.sleep(10)
    return records


def score(records: Row) -> Row:
    refs = load("references")
    if records.keys() - refs.keys():
        raise ValueError("unrecognized receipt")
    arms: dict[str, Row] = {"compiler": {}, "hybrid": {}}
    reasons = {}
    agreement = []
    for c, wire in zip(load("inputs"), plan(), strict=True):
        key = c["id"]
        p = Packet.model_validate(c["packet"])
        row = records.get(key, {})
        if key in records and row.get("request_pin") != pin(wire):
            raise ValueError("wrong request")
        answer = row.get("answer")
        if answer is not None:
            if row.get("http") != 200 or row.get("cost") != 0:
                raise ValueError("unverified answer")
            term = independent(p)
            if term and term.model_dump() == answer:
                agreement.append(key)
        local, _ = check(p, None, outage="unavailable")
        hybrid, reason = check(p, answer, outage=classify(row))
        reasons[key] = reason
        for arm, result in (("compiler", local), ("hybrid", hybrid)):
            arms[arm][key] = evaluate(refs[key], result)
    summaries = {}
    for arm, rows in arms.items():
        s = summarize(rows, refs)
        s["recall"] = s["exact_discrepancy_minor"] / s["discrepancy_minor"]
        s["wrong_outputs"] = [k for k, v in rows.items() if v.get("unsafe")]
        s["clean_correct"] = [
            k for k, v in rows.items() if refs[k]["expected_delta_minor"] == 0 and v["correct"]
        ]
        s["outputs"] = [k for k, v in rows.items() if v.get("action") == "analyze"]
        summaries[arm] = s
    return dict(
        attempts=len(records),
        verified_responses=sum("answer" in v for v in records.values()),
        formula_agreement=agreement,
        receipt_pin=pin(records),
        scores=summaries,
        hybrid_reasons=reasons,
        release_allowed=False,
    )


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    if not args.execute:
        print(json.dumps(score({})["scores"]["compiler"], indent=2))
        return
    from revenue_schedule_comparison import CONNECTIONS, credential

    ledger = CONNECTIONS["openrouter"][0]
    with closing(sqlite3.connect(ledger.as_uri() + "?mode=rw", uri=True)) as db:
        grant = json.loads(db.execute("SELECT document FROM authorization").fetchone()[0])
        key = credential("openrouter", {"credential_pin": grant["credential_sha256"]})
        with httpx.Client(timeout=60, follow_redirects=False) as client:
            status = client.get(
                "https://openrouter.ai/api/v1/key", headers={"Authorization": "Bearer " + key}
            )
            status.raise_for_status()
            remaining = status.json()["data"]["free_model_daily_requests"]["remaining"]
            if remaining < 12:
                raise ValueError("insufficient Free quota")
            for table, column in (("revenue_rates_v6", "result"), ("revenue_value_v8", "receipt")):
                if (
                    db.execute(
                        f"SELECT count(*) FROM {table} WHERE {column} IS NOT NULL"
                    ).fetchone()[0]
                    != 12
                ):
                    raise ValueError("prior allocation incomplete")
            records = execute(db, client, key)
    for label, output in (("observations", records), ("results", score(records))):
        with (DATA / f"revenue-formula-{label}-v9.json").open("x", encoding="utf8") as fp:
            json.dump(output, fp, indent=2)
            fp.write("\n")


if __name__ == "__main__":
    main()
