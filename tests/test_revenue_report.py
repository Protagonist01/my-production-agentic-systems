"""Check published comparisons against the versioned aggregate reports offline."""

import json
import re
from pathlib import Path

DOCS = Path(__file__).resolve().parents[1] / "docs"


def test_revenue_evidence_report():
    report = (DOCS / "revenue-evaluation-report.md").read_text(encoding="utf8")
    for link in re.findall(r"\]\(([^)]+)\)", report):
        if not link.startswith("https://"):
            assert (DOCS / link).is_file(), link

    def data(name):
        return json.loads((DOCS / "data" / name).read_text(encoding="utf8"))

    scope = data("revenue-scope-demo-20261118.json")
    n = scope["observed_slots"]
    assert n + scope["unrun"] == scope["scheduled_slots"]
    assert n == scope["local_blocks"] + scope["model_outputs"] + scope["http_429"]
    for label, metric in (
        ("rules", "rules_correct_same_slots"),
        ("Gemini plus local checks", "correct"),
        ("always review", "always_review_correct_same_slots"),
    ):
        assert f"{label} {scope[metric]}/{n}" in report
    assert f"{scope['unrun']} of {scope['scheduled_slots']} slots unrun" in report
    assert f"p95 of {scope['p95_domain_seconds']:.2f} seconds" in report
    assert scope["billing_cost"] is None

    offline = data("revenue-r7-offline-v1.json")
    original = offline["original"]["always_abstain"]["all"]
    assert f"{original['correct']}/{original['cases']} questions" in report
    assert f"{original['matched_spans']}/{original['reference_spans']} reference spans" in report
    for label, key in (
        ("Full", "full_engine"),
        ("Without amendments and credits", "without_amendments_or_credits"),
        ("Always review", "engine_disabled_review"),
    ):
        row = offline["synthetic"][key]["all"]
        cells = [label] + [
            f"{row[a]}/{row[b]}"
            for a, b in (
                ("correct", "cases"),
                ("detected_discrepancies", "discrepancies"),
                ("detected_discrepancy_minor", "discrepancy_minor"),
                ("false_alarms", "benign"),
            )
        ]
        assert "| " + " | ".join(cells) + " |" in report

    replay = data("revenue-walkthrough-observed-v1.json")
    assert replay["ledger_entries"] == 1 and replay["provider_calls"] == 0
    assert replay["duplicate_same_receipt"] and replay["same_receipt_after_restart"]
