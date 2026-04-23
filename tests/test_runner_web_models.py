"""Unit tests for WizardSubmission and SettlementResult Pydantic models."""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from src.runner import SettlementResult, WizardSubmission


def test_wizard_submission_requires_all_three_blocks():
    sub = WizardSubmission(
        dispute_context={
            "party_a_name": "Alpha",
            "party_b_name": "Beta",
            "one_line_summary": "Invoice dispute.",
            "disputed_amount_pence": 1_200_000,
        },
        party_a={"preferred_payment_pence": 1_200_000},
        party_b={"preferred_payment_pence": 600_000},
    )
    assert sub.dispute_context["disputed_amount_pence"] == 1_200_000


def test_wizard_submission_rejects_missing_block():
    with pytest.raises(ValidationError):
        WizardSubmission(dispute_context={}, party_a={})     # type: ignore[call-arg]


def test_settlement_result_success_shape():
    r = SettlementResult(
        status="success",
        settlement_markdown="# SETTLEMENT AGREEMENT\n...",
        impasse_artefact=None,
        decision_record_dump={"nash_product": 123},
    )
    assert r.status == "success"
    assert r.settlement_markdown is not None


def test_settlement_result_impasse_shape():
    r = SettlementResult(
        status="impasse",
        settlement_markdown=None,
        impasse_artefact="# IMPASSE\n...",
        decision_record_dump=None,
    )
    assert r.settlement_markdown is None
    assert r.impasse_artefact is not None
