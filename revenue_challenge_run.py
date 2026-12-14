"""Bounded fictional assessment runner. A reservation is never retried."""

import argparse
import json
import sqlite3
import time
from contextlib import closing

import httpx

from revenue_benchmark import DATA, Row, pin
from revenue_demo_model import MODEL
from revenue_terms import Terms, wire

INPUT_PIN = "c5464817bb24e3b21579de937181f658076808c8425cd1ac968f67f086ea5af1"


def requests() -> list[Row]:
    rows: list[Row] = json.loads((DATA / "revenue-challenge-inputs-v1.json").read_bytes())
    if len(rows) != 12 or pin(rows) != INPUT_PIN:
        raise ValueError("challenge changed")
    return [wire(c, MODEL) for c in rows]


def reserve(db: sqlite3.Connection, slot: int, digest: str) -> None:
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS revenue_x12_v1 (
            slot INTEGER PRIMARY KEY CHECK(slot BETWEEN 1 AND 12),
            request_pin TEXT NOT NULL UNIQUE, result TEXT)""")
        db.execute("INSERT INTO revenue_x12_v1 VALUES (?,?,NULL)", (slot, digest))


def decode(body: Row) -> Terms:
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
    return Terms.model_validate_json(message["content"])


def execute(db: sqlite3.Connection, client: httpx.Client, key: str) -> None:
    for slot, payload in enumerate(requests(), 1):
        reserve(db, slot, pin(payload))
        start = time.monotonic()
        result: Row = {}
        try:
            response = client.post(
                "https://openrouter.ai/api/v1/chat/completions",
                json=payload,
                headers={"Authorization": "Bearer " + key},
            )
            result["http"] = response.status_code
            if response.status_code == 200:
                body = response.json()
                result["response_pin"] = pin(body)
                result["answer"] = decode(body).model_dump()
                result["cost"] = 0
            else:
                result["failure"] = "http"
        except (httpx.HTTPError, ValueError, KeyError, AttributeError, TypeError) as exc:
            result["failure"] = type(exc).__name__
        result["seconds"] = round(time.monotonic() - start, 3)
        with db:
            db.execute(
                "UPDATE revenue_x12_v1 SET result=? WHERE slot=? AND result IS NULL",
                (json.dumps(result), slot),
            )
        print(slot, result.get("http"), result.get("failure", "verified"), flush=True)
        if result.get("http") in (400, 401, 402, 403, 404, 429) or (
            "failure" in result
            and result["failure"] not in ("ValidationError", "ReadTimeout", "http")
        ):
            break
        if slot < 12:
            time.sleep(4)


def readback(db: sqlite3.Connection) -> dict[str, Row]:
    plan = requests()
    records = {}
    for slot, digest, result in db.execute(
        "SELECT slot,request_pin,result FROM revenue_x12_v1 ORDER BY slot"
    ):
        if digest != pin(plan[slot - 1]):
            raise ValueError("request pin changed")
        records[f"X{slot:02}"] = json.loads(result) if result else {"failure": "unsettled"}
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
        records = readback(db)
        print("reserved", len(records), "verified", sum("answer" in r for r in records.values()))


if __name__ == "__main__":
    main()
