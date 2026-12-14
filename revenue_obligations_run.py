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

from revenue_benchmark import DATA, Row, pin
from revenue_challenge_run import decode
from revenue_demo_model import MODEL
from revenue_obligations import Packet, request

PINS = {
    "sources": "c181015261f0e012040ef9f618844cc48489a5134b2ae48a30465b838c95cd13",
    "inputs": "812e62c01730deff4958dc0ba898b3833da92b7631be8efc5efdde4585e71d62",
    "references": "9f1c611a38b88aaea54b657d27d7862b35392543c87084329ca15f28e9749cf7",
    "requests": "fd4114e8773d6fff43e202952e6f5ecf339ba58f9494ceb8f86ff2f24f7c9f0e",
}


def checked(name: str) -> Any:
    value = json.loads((DATA / f"revenue-obligations-{name}-v5.json").read_bytes())
    if pin(value) != PINS[name]:
        raise ValueError("cohort changed")
    return value


def plan() -> list[Row]:
    frozen = (DATA / "revenue-obligations-freeze-v5.json").read_text(encoding="utf8")
    if (
        hashlib.sha256(frozen.encode()).hexdigest()
        != "3c49cb075ebe4d74f4ace8b1830531152b741d5a752e54626ab94fb4cd62940c"
    ):
        raise ValueError("protocol changed")
    for name, digest in json.loads(frozen)["files"].items():
        contents = Path(__file__).with_name(name + ".py").read_text(encoding="utf8")
        if hashlib.sha256(contents.encode()).hexdigest() != digest:
            raise ValueError("candidate changed")
    payloads = [request(Packet.model_validate(c["packet"]), MODEL) for c in checked("inputs")]
    if len(payloads) != 12 or pin(payloads) != PINS["requests"]:
        raise ValueError("wire changed")
    return payloads


def execute(db: sqlite3.Connection, client: httpx.Client, key: str) -> None:
    run_slots(db, client, key, plan(), "revenue_obligations_v5")


def run_slots(
    db: sqlite3.Connection, client: httpx.Client, key: str, payloads: list[Row], table: str
) -> None:
    if table not in ("revenue_obligations_v5", "revenue_rates_v6") or len(payloads) != 12:
        raise ValueError("unexpected budget")
    for slot, payload in enumerate(payloads, 1):
        with db:
            db.execute("BEGIN IMMEDIATE")
            db.execute(f"""CREATE TABLE IF NOT EXISTS {table} (
                slot INTEGER PRIMARY KEY CHECK(slot BETWEEN 1 AND 12),
                digest TEXT NOT NULL UNIQUE, result TEXT)""")
            db.execute(f"INSERT INTO {table} VALUES(?,?,NULL)", (slot, pin(payload)))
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
                f"UPDATE {table} SET result=? WHERE slot=? AND result IS NULL",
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
    for slot, digest, result in db.execute("SELECT * FROM revenue_obligations_v5 ORDER BY slot"):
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
