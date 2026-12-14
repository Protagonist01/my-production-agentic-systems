"""One prospectively pinned public-excerpt study. No access to the application ledger."""

import argparse
import hashlib
import json
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from typing import Any

import httpx

from revenue_authority import packet
from revenue_benchmark import DATA, Row, pin
from revenue_challenge_run import decode
from revenue_demo_model import MODEL

PINS = {
    "inputs": "de9c8b207d929746b4173ece2f889f3ac526aed1462dae9a6e72c9d2885251f0",
    "references": "142d02ab437e4392fbf3e93c823ac21ae56b898bb67b4c8d519935ebf29e3f41",
    "sources": "26367fce88cce6f514120bca6e25cb23016e45bb725bf128f24fd0b479053924",
    "requests": "b43738b92f36dad653a77813f58b57d411eea08f8b4a70846083ba606502b154",
}


def checked(name: str) -> Any:
    value = json.loads((DATA / f"revenue-prospective-{name}-v3.json").read_bytes())
    if pin(value) != PINS[name]:
        raise ValueError("cohort changed")
    return value


def plan() -> list[Row]:
    frozen = (DATA / "revenue-prospective-freeze-v3.json").read_text(encoding="utf8")
    if (
        hashlib.sha256(frozen.replace(chr(10), chr(13) + chr(10)).encode()).hexdigest()
        != "2cd2f3d62b86929faccc1c82513e4048c5416ae357118f1f15a4a418b65341e3"
    ):
        raise ValueError("protocol changed")
    for name, digest in json.loads(frozen)["files"].items():
        contents = Path(__file__).with_name(name + ".py").read_text(encoding="utf8")
        if hashlib.sha256(contents.encode()).hexdigest() != digest:
            raise ValueError("candidate changed")
    payloads = [packet(c, MODEL) for c in checked("inputs")]
    if len(payloads) != 12 or pin(payloads) != PINS["requests"]:
        raise ValueError("wire changed")
    return payloads


def execute(db: sqlite3.Connection, client: httpx.Client, key: str) -> None:
    for slot, payload in enumerate(plan(), 1):
        with db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("""CREATE TABLE IF NOT EXISTS revenue_fresh_v3 (
                slot INTEGER PRIMARY KEY CHECK(slot BETWEEN 1 AND 12),
                digest TEXT NOT NULL UNIQUE, result TEXT)""")
            db.execute("INSERT INTO revenue_fresh_v3 VALUES(?,?,NULL)", (slot, pin(payload)))
        start = time.monotonic()
        row: Row = {}
        try:
            response = client.post(
                "https://openrouter.ai/api/v1/chat/completions",
                json=payload,
                headers={"Authorization": "Bearer " + key},
            )
            row["http"] = response.status_code
            if response.status_code == 200:
                body = response.json()
                row["answer"] = decode(body).model_dump()
                row["cost"] = 0
                row["response_pin"] = pin(body)
            else:
                row["failure"] = "http"
        except (httpx.HTTPError, ValueError, TypeError, KeyError, AttributeError) as err:
            row["failure"] = type(err).__name__
        row["seconds"] = round(time.monotonic() - start, 3)
        with db:
            db.execute(
                "UPDATE revenue_fresh_v3 SET result=? WHERE slot=? AND result IS NULL",
                (json.dumps(row), slot),
            )
        print(slot, row.get("http"), row.get("failure", "verified"), flush=True)
        if row.get("http") in (400, 401, 402, 403, 404, 429) or row.get("failure") not in (
            None,
            "http",
            "ValidationError",
            "ReadTimeout",
        ):
            break
        if slot < 12:
            time.sleep(4)


def readback(db: sqlite3.Connection) -> Row:
    inputs = checked("inputs")
    payloads = plan()
    records = {}
    for slot, digest, result in db.execute("SELECT * FROM revenue_fresh_v3 ORDER BY slot"):
        if digest != pin(payloads[slot - 1]):
            raise ValueError("request mismatch")
        row = json.loads(result) if result else {"failure": "unsettled"}
        row["request_pin"] = digest
        records[inputs[slot - 1]["id"]] = row
    return records


def main() -> None:
    from revenue_schedule_comparison import CONNECTIONS, credential

    parser = argparse.ArgumentParser()
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    ledger = CONNECTIONS["openrouter"][0]
    with closing(sqlite3.connect(ledger.as_uri() + "?mode=rw", uri=True)) as db:
        if args.execute:
            grant = json.loads(db.execute("SELECT document FROM authorization").fetchone()[0])
            key = credential("openrouter", {"credential_pin": grant["credential_sha256"]})
            with httpx.Client(timeout=60, follow_redirects=False) as client:
                execute(db, client, key)
        rows = readback(db)
        print("reserved", len(rows), "verified", sum("answer" in r for r in rows.values()))


if __name__ == "__main__":
    main()
