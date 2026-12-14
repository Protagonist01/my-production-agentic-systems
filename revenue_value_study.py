"""Frozen complex-terms benchmark. Separate receipts for twelve public cases."""

import hashlib
import json
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from typing import Any

import httpx

from revenue_benchmark import DATA, Row, pin
from revenue_challenge_run import decode
from revenue_demo_model import MODEL
from revenue_obligations import Packet, request
from revenue_value import compare

FREEZE = "439d917b83b436bff835c2c1a027f71c00b70dd637d1b863614f0f49423002bf"


def load(name: str) -> Any:
    return json.loads((DATA / f"revenue-value-{name}-v8.json").read_bytes())


def payloads() -> list[Row]:
    calls = []
    for c in load("inputs"):
        obj = request(Packet.model_validate(c["packet"]), MODEL)
        prompt = obj["messages"][0]["content"].replace(
            "total_minor = rate times quantity", "total_minor = charge under the governing formula"
        )
        obj["messages"][0]["content"] = (
            prompt
            + """ Signed metadata and dates are verified. For hourly
services the quantity is approved hours in this period. For a full monthly fee use one.
Interpret the complete pricing language, including minimums, ceilings and conditions.
All hours are for one month. For incremental clauses bill only the excess component.
Use review for contradictory written and numeric prices or insufficient daily breakdown.
When an inactive rider leaves the base effective use that base alone. For non-linear hourly
fees report the stated hourly price and the actual total after the constraint.
Quote the full winning excerpt verbatim. Never calculate with an invented term."""
        )
        calls.append(obj)
    return calls


def plan() -> list[Row]:
    freeze = load("freeze")
    if pin(freeze) != FREEZE:
        raise ValueError("protocol changed")
    for name, digest in freeze["files"].items():
        raw = Path(__file__).with_name(name + ".py").read_text(encoding="utf8")
        if hashlib.sha256(raw.encode()).hexdigest() != digest:
            raise ValueError("code changed")
    for name, digest in freeze["data"].items():
        if pin(load(name)) != digest:
            raise ValueError("inputs changed")
    calls = payloads()
    if len(calls) != 12 or pin(calls) != freeze["requests"]:
        raise ValueError("wire changed")
    return calls


def execute(db: sqlite3.Connection, client: httpx.Client, key: str) -> Row:
    calls = plan()
    with db:
        db.execute("""CREATE TABLE IF NOT EXISTS revenue_value_v8 (
            slot INTEGER PRIMARY KEY CHECK(slot BETWEEN 1 AND 12),
            digest TEXT NOT NULL UNIQUE, receipt TEXT)""")
    saved = db.execute("SELECT * FROM revenue_value_v8 ORDER BY slot").fetchall()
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
            db.execute("INSERT INTO revenue_value_v8 VALUES(?,?,NULL)", (i + 1, digest))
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
                "UPDATE revenue_value_v8 SET receipt=? WHERE slot=? AND receipt IS NULL",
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
    for c, wire in zip(load("inputs"), plan(), strict=True):
        row = records.get(c["id"])
        if row is None:
            continue
        if row.get("request_pin") != pin(wire) or (
            "answer" in row and (row.get("cost") != 0 or row.get("http") != 200)
        ):
            raise ValueError("unverified receipt")
    return dict(
        attempts=len(records),
        pin=pin(records),
        **compare(load("inputs"), load("references"), records),
    )


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    if not args.execute:
        print(json.dumps(score({}), indent=2))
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
            records = execute(db, client, key)
    for label, output in (("observations", records), ("results", score(records))):
        with (DATA / f"revenue-value-{label}-v8.json").open("x", encoding="utf8") as fp:
            json.dump(output, fp, indent=2)
            fp.write("\n")


if __name__ == "__main__":
    main()
