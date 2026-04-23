"""Integration test for run_web_session using a mocked mediator client."""
from __future__ import annotations

from unittest.mock import MagicMock

from src.runner import SettlementResult, WizardSubmission, run_web_session


def _offline_mediator_factory():
    """Return a MagicMock Anthropic client whose rationale reply is canned JSON."""
    canned = (
        '{"settlement_summary": "The parties agree on a mutually acceptable '
        'resolution.", "why_this": "Greatest mutual benefit over each party\'s '
        'alternatives.", "issue_rationales": []}'
    )
    m = MagicMock()
    m.messages.create.return_value = MagicMock(content=[MagicMock(text=canned)])
    return m


def _example_submission() -> WizardSubmission:
    """A simple submission where both parties prefer the same payment amount.
    Nash optimum exists; run_web_session should return a success result."""
    return WizardSubmission(
        dispute_context={
            "party_a_name": "Alpha Co",
            "party_b_name": "Beta Co",
            "one_line_summary": "Service fee dispute.",
            "disputed_amount_pence": 1_200_000,
        },
        party_a={
            "preferred_payment_pence": 1_200_000,
            "walkaway_payment_pence": 900_000,
            "timeline_preference": "immediate",
            "interest_preference": "statutory",
            "written_release_preference": "no",
            "worth_timeline_pence": 50_000,
            "worth_interest_pence": 20_000,
            "worth_release_pence": 30_000,
            "batna_escalation": "small_claims",
            "batna_cost_pence": 200_000,
            "batna_duration_months": 6,
            "batna_p_success": 0.75,
            "batna_p_collection": 0.85,
        },
        party_b={
            "preferred_payment_pence": 1_200_000,
            "walkaway_payment_pence": 1_200_000,
            "timeline_preference": "90d",
            "interest_preference": "none",
            "written_release_preference": "yes",
            "worth_timeline_pence": 30_000,
            "worth_interest_pence": 30_000,
            "worth_release_pence": 80_000,
            "batna_escalation": "defend_small_claims",
            "batna_cost_pence": 250_000,
            "batna_duration_months": 7,
            "batna_p_success": 0.4,
            "batna_p_collection": 1.0,
        },
    )


def test_run_web_session_produces_success_result():
    result = run_web_session(
        submission=_example_submission(),
        mediator_anthropic_factory=_offline_mediator_factory,
    )
    assert isinstance(result, SettlementResult)
    assert result.status == "success"
    assert result.settlement_markdown is not None
    assert "SETTLEMENT AGREEMENT" in result.settlement_markdown


def test_run_web_session_produces_impasse_when_batnas_exclude_all_settlements():
    sub = _example_submission()
    # Party A's BATNA exceeds their maximum achievable utility from any settlement.
    # Set disputed amount higher for Party A's scenario so their BATNA can be large,
    # but Party A only wants a much smaller payment (and values other issues at 0).
    # This creates a gap: no settlement payment will satisfy A's high BATNA.
    sub = sub.model_copy(update={
        "dispute_context": {**sub.dispute_context, "disputed_amount_pence": 5_000_000},
        "party_a": {
            **sub.party_a,
            "preferred_payment_pence": 500_000,  # Will snap to nearest in domain
            "worth_timeline_pence": 0,
            "worth_interest_pence": 0,
            "worth_release_pence": 0,
            "batna_p_success": 1.0,  # Will surely win in escalation
            "batna_p_collection": 1.0,
            "batna_cost_pence": 0,
        },
    })
    result = run_web_session(
        submission=sub,
        mediator_anthropic_factory=_offline_mediator_factory,
    )
    assert result.status == "impasse"
    assert result.impasse_artefact is not None
    assert result.settlement_markdown is None
