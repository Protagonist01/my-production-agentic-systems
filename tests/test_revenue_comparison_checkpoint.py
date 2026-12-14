import pytest

from revenue_comparison_checkpoint import checkpoint, rates, replay


def test_current_studies():
    r = checkpoint()
    assert not r["release_allowed"]
    for study in r["studies"].values():
        assert study["answers"] + len(study["failed"]) == study["attempts"]
        assert study["attempts"] + len(study["remaining"]) == 12


def test_inconsistent_exports():
    cases = rates.load("inputs")
    calls = rates.plan()
    records = rates.load("observations-6")
    saved = rates.load("results-6")

    def inspect(rows, report=saved):
        return replay("rates", rows, report, cases, calls, rates.score)

    result = inspect(records)
    assert result["answers"] == 3 and len(result["failed"]) == 3
    assert len(result["remaining"]) == 6
    for bad in (dict(request_pin="wrong"), dict(failure="http"), dict(cost=1), dict(answer=None)):
        with pytest.raises(ValueError):
            inspect({**records, "M1": {**records["M1"], **bad}})
    with pytest.raises(ValueError):
        inspect(records, {**saved, "attempts": 12})
