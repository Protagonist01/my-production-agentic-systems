"""One new capped Free allocation, with read-only receipt export by default."""

import argparse
import json
import sqlite3
from contextlib import closing

import httpx

from revenue_benchmark import DATA, Row, pin
from revenue_obligations_run import run_slots
from revenue_rates_study import load, plan, score


def readback(db: sqlite3.Connection) -> Row:
    inputs = load("inputs")
    requests = plan()
    rows = {}
    for slot, digest, receipt in db.execute("SELECT * FROM revenue_rates_v6 ORDER BY slot"):
        if digest != pin(requests[slot - 1]):
            raise ValueError("wrong receipt")
        row = json.loads(receipt) if receipt else {"failure": "unsettled"}
        row["request_pin"] = digest
        rows[inputs[slot - 1]["id"]] = row
    return rows


def main() -> None:
    from revenue_schedule_comparison import CONNECTIONS, credential

    parser = argparse.ArgumentParser()
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    ledger = CONNECTIONS["openrouter"][0]
    with closing(sqlite3.connect(ledger.as_uri() + "?mode=rw", uri=True)) as db:
        if args.execute:
            payloads = plan()
            grant = json.loads(db.execute("SELECT document FROM authorization").fetchone()[0])
            key = credential("openrouter", {"credential_pin": grant["credential_sha256"]})
            with httpx.Client(timeout=60, follow_redirects=False) as client:
                run_slots(db, client, key, payloads, "revenue_rates_v6")
        records = readback(db)
    result = score(records)
    for name, content in (("observations", records), ("results", result)):
        path = DATA / f"revenue-rates-{name}-v6.json"
        if path.exists() and load(name) != content:
            raise ValueError("preserve prior evidence")
        path.write_text(json.dumps(content, indent=2) + "\n", encoding="utf8")
    for arm, s in result["scores"].items():
        print(
            arm,
            s["correct"],
            s["exact_discrepancy_minor"],
            s["discrepancy_minor"],
            s["wrong_financial_outputs"],
            s["wrong_or_missing"],
        )
    print(result["hybrid_reasons"], result["model_basis_errors"])


if __name__ == "__main__":
    main()
