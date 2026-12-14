"""Only unreserved slots after v6 throttling. Never resend a consumed request."""

import json
import sqlite3
import time
from contextlib import closing

import httpx

from revenue_benchmark import DATA, Row, pin
from revenue_challenge_run import decode
from revenue_rates_run import readback
from revenue_rates_study import load, plan, score


def remaining(db: sqlite3.Connection, client: httpx.Client, key: str) -> None:
    payloads = plan()
    rows = readback(db)
    if not rows or list(rows.values())[-1].get("http") != 429:
        raise ValueError("throttle checkpoint required")
    if any(rows.get(k) != v for k, v in load("observations").items()):
        raise ValueError("changed history")
    for slot in range(len(rows) + 1, 13):
        payload = payloads[slot - 1]
        with db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("INSERT INTO revenue_rates_v6 VALUES(?,?,NULL)", (slot, pin(payload)))
        start = time.monotonic()
        row: Row = {}
        try:
            r = client.post(
                "https://openrouter.ai/api/v1/chat/completions",
                json=payload,
                headers={"Authorization": "Bearer " + key},
            )
            row["http"] = r.status_code
            if r.status_code == 200:
                body = r.json()
                row.update(answer=decode(body).model_dump(), cost=0, response_pin=pin(body))
            else:
                row["failure"] = "http"
                if r.status_code == 429:
                    error = r.text.casefold()
                    row["limit"] = (
                        "daily"
                        if "per-day" in error or "daily" in error
                        else ("upstream" if "upstream" in error else "unknown")
                    )
                    print(
                        row["limit"],
                        "retry after seconds",
                        r.headers.get("retry-after", "unspecified"),
                        flush=True,
                    )
        except (httpx.HTTPError, ValueError, KeyError, AttributeError, TypeError) as err:
            row["failure"] = type(err).__name__
        row["seconds"] = round(time.monotonic() - start, 3)
        with db:
            db.execute(
                "UPDATE revenue_rates_v6 SET result=? WHERE slot=? AND result IS NULL",
                (json.dumps(row), slot),
            )
        print(slot, row.get("http"), row.get("failure", "verified"), flush=True)
        if "failure" in row:
            break
        if slot < 12:
            time.sleep(20)


def main() -> None:
    from revenue_schedule_comparison import CONNECTIONS, credential

    ledger = CONNECTIONS["openrouter"][0]
    with closing(sqlite3.connect(ledger.as_uri() + "?mode=rw", uri=True)) as db:
        grant = json.loads(db.execute("SELECT document FROM authorization").fetchone()[0])
        key = credential("openrouter", {"credential_pin": grant["credential_sha256"]})
        with httpx.Client(timeout=60, follow_redirects=False) as client:
            remaining(db, client, key)
        rows = readback(db)
    report = score(rows)
    for name, data in (("observations", rows), ("results", report)):
        with (DATA / f"revenue-rates-{name}-{len(rows)}-v6.json").open("x", encoding="utf8") as out:
            json.dump(data, out, indent=2)
            out.write("\n")
    for arm, s in report["scores"].items():
        print(
            arm,
            s["correct"],
            s["exact_discrepancy_minor"],
            s["wrong_financial_outputs"],
            s["correct_clean_invoices"],
            s["wrong_or_missing"],
        )
    print(report["hybrid_reasons"], report["model_basis_errors"])


if __name__ == "__main__":
    main()
