"""Run the existing approval journey with SQL-backed model receipts and a stub gateway."""

import test_revenue_demo_e2e as journey
from test_revenue_operations import app as app

from revenue_demo import DemoService
from revenue_demo_model import Answer, Evidence, ModelReceipts, setup_model_receipts


def test_assessment_receipt_through_restart(app, monkeypatch):
    server, trial, _ = app
    setup = journey.setup_console

    def initialize(admin, name):
        setup(admin, name)
        setup_model_receipts(admin, name)

    monkeypatch.setattr(journey, "setup_console", initialize)
    calls = []

    def extract(document):
        import json

        calls.append(document)
        values = dict(line.split("=", 1) for line in document.splitlines() if "=" in line)
        return Answer(
            evidence=tuple(
                Evidence(field=k, value=json.loads(values[k]), quote=f"{k}={values[k]}")
                for k in ("seats", "unit_price_minor")
            )
        )

    def build(store, recorder):
        receipts = ModelReceipts(lambda: server.connect_trial(trial))
        return DemoService(store, recorder, model=(extract, receipts))

    monkeypatch.setattr(journey, "DemoService", build)
    journey.test_entire_constructed_walkthrough_rejects_bypasses_and_survives_reconstruction(app)
    assert len(calls) == 3
