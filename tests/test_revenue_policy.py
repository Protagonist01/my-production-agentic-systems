"""Assessment policy tests on held-back monthly examples. No real ledger changes."""

import pytest
from agent_harness.release_contracts import sha256
from revenue_integrity.extraction import synthetic_document
from test_revenue_demo import ReadOnlyStore

from revenue_demo import Analyze, DemoCase, DemoService, cases, principal
from revenue_demo_model import Answer, Evidence
from revenue_profiling import Recorder


@pytest.mark.parametrize(
    ("price", "seats", "issued", "expected"),
    [
        (5500, 3, 15000, 1500),
        (5500, 3, 16500, 0),
        (11500, 2, 24000, -1000),
        (11500, 2, 23000, 0),
        (2500, 8, 19600, 400),
        (2500, 8, 20000, 0),
        (1500, 4, 6500, -500),
        (1500, 4, 6000, 0),
    ],
)
def test_new_sim_schedule(price, seats, issued, expected):
    # Manually mapped schedule A rates. Invented seat counts, dates, invoices and SIM currency.
    base = cases()[0]
    terms = base.billing.terms.model_copy(update={"seats": seats, "unit_price_minor": price})
    billing = base.billing.model_copy(
        update={
            "terms": terms,
            "invoice": base.billing.invoice.model_copy(update={"amount_minor": issued}),
        }
    )
    doc = synthetic_document(base.case_id, terms)
    case = DemoCase.model_validate(
        {
            **base.model_dump(),
            "billing": billing,
            "document": doc,
            "binding": base.binding.model_copy(
                update={"document_sha256": sha256(doc.text.encode())}
            ),
        }
    )
    store = ReadOnlyStore()
    store.rows = tuple(
        r.model_copy(update={"amount_minor": issued, "billing_input": billing})
        if r.resource_id == case.invoice_id
        else r
        for r in store.rows
    )

    class Receipts:
        accepted = False

        def reserve(self, actor, digest):
            return 1

        def accept(self, slot):
            self.accepted = True

    receipts = Receipts()

    def extract(text):
        assert text == doc.text
        return Answer(
            evidence=(
                Evidence(field="seats", value=seats, quote=f"seats={seats}"),
                Evidence(field="unit_price_minor", value=price, quote=f"unit_price_minor={price}"),
            )
        )

    service = DemoService(store, Recorder(), model=(extract, receipts))
    service.catalog[case.case_id] = case
    result = service.analyze(
        principal("operator"),
        Analyze(case_id=case.case_id, document=doc.text, question="Check this invoice."),
    )
    assert result["delta_minor"] == expected
    assert result["action"] == ("proposable" if expected else "no_change")
    assert receipts.accepted and store.writes == 0


def test_equal_total_cannot_hide_conflicting_terms():
    case = cases()[2]
    doc = synthetic_document(
        case.case_id, case.billing.terms.model_copy(update={"seats": 6, "unit_price_minor": 500})
    )
    case = case.model_copy(
        update={
            "document": doc,
            "binding": case.binding.model_copy(
                update={"document_sha256": sha256(doc.text.encode())}
            ),
        }
    )
    service = DemoService(ReadOnlyStore(), Recorder())
    service.catalog[case.case_id] = case
    result = service.analyze(
        principal("operator"),
        Analyze(case_id=case.case_id, document=doc.text, question="Check this invoice."),
    )
    assert result["action"] == "review" and result["expected_minor"] is None
