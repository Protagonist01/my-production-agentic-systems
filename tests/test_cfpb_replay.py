"""Authored replay state is scoped to the authenticated login."""

import pytest
from cfpb_triage.evaluation_store import WorkCommand
from cfpb_triage.replay import Replay, summary
from test_cfpb_desk import actor


def test_same_reviewer_two_logins_and_reset_are_isolated():
    user = actor("invented")
    replay = Replay()
    first = replay.handle(user, "first", reset=True)["cases"][0]["case_id"]
    second = replay.handle(user, "second", reset=True)["cases"][0]["case_id"]
    with pytest.raises(PermissionError):
        replay.handle(user.model_copy(update={"role": "viewer"}), "first", reset=True)
    with pytest.raises(LookupError):
        replay.handle(user, "second", first)
    start = WorkCommand(command_id="start", operation="start", expected_version=1)
    replay.handle(user, "second", second, start)
    replay.handle(user, "first", reset=True)
    with pytest.raises(LookupError):
        replay.handle(user, "first", first, start)
    assert replay.handle(user, "second", second)["version"] == 2


def test_manual_summary_never_distinguishes_failed_from_missing():
    user = actor("invented")
    replay = Replay()
    case = replay.handle(user, "first", reset=True)["cases"][-1]["case_id"]
    row = replay.handle(user, "first", case)
    assert summary(row)["status"] == "candidate_failed"
    row["arm"] = "manual"
    assert summary(row) == summary(dict(row, result=None))
    assert {"reason", "review_reason", "scope", "priority"}.isdisjoint(summary(row))


def test_assisted_queue_projects_only_summary_fields():
    replay = Replay()
    transfer, unrelated, _, failure = replay.handle(actor("invented"), "first", reset=True)["cases"]
    assert transfer["scope"] == "in_scope" and transfer["priority"] == "elevated"
    assert transfer["reason"] == transfer["review_reason"] == "risk_or_ambiguity"
    assert unrelated["scope"] == "out_of_scope" and unrelated["priority"] is None
    assert failure["reason"] == "operational_failure" and failure["scope"] is None
    assert {"result", "complaint", "prediction", "attempts"}.isdisjoint(transfer)
