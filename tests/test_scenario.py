import pytest

from scenarios import sme_payment
from src.personas import PersonaDefinition
from src.principal import (
    Principal,
    QuestionIntent,
    ScriptedBackend,
    ScriptedReplies,
)
from src.utility import IssueDefinition


def test_scenario_has_four_stated_issues():
    assert isinstance(sme_payment.ISSUES, list)
    names = [i.name for i in sme_payment.ISSUES]
    assert names == ["payment_amount", "payment_timeline", "interest", "written_release"]
    assert all(isinstance(i, IssueDefinition) for i in sme_payment.ISSUES)


def test_scenario_personas_are_valid_pydantic():
    assert isinstance(sme_payment.PERSONA_A, PersonaDefinition)
    assert isinstance(sme_payment.PERSONA_B, PersonaDefinition)
    assert sme_payment.PERSONA_A.party_name
    assert sme_payment.PERSONA_B.party_name


def test_scripted_replies_cover_core_intents():
    must_have = {
        QuestionIntent.ASK_DISPUTE_FACTS,
        QuestionIntent.ASK_PREFERRED_PAYMENT,
        QuestionIntent.ASK_WALKAWAY_PAYMENT,
        QuestionIntent.ASK_BATNA_PARAMS,
        QuestionIntent.RATIFY_PROPOSAL,
    }
    assert isinstance(sme_payment.SCRIPTED_REPLIES_A, ScriptedReplies)
    assert must_have <= set(sme_payment.SCRIPTED_REPLIES_A.entries.keys())
    assert must_have <= set(sme_payment.SCRIPTED_REPLIES_B.entries.keys())


def test_scripted_backend_responds_to_all_core_intents():
    for replies in (sme_payment.SCRIPTED_REPLIES_A, sme_payment.SCRIPTED_REPLIES_B):
        principal = Principal(backend=ScriptedBackend(replies=replies))
        for intent in [
            QuestionIntent.ASK_DISPUTE_FACTS,
            QuestionIntent.ASK_PREFERRED_PAYMENT,
            QuestionIntent.ASK_WALKAWAY_PAYMENT,
            QuestionIntent.RATIFY_PROPOSAL,
        ]:
            reply = principal.respond("q", intent)
            assert isinstance(reply, str)
            assert reply  # non-empty


# ---------------------------------------------------------------------------
# E2E runner test
# ---------------------------------------------------------------------------
from pathlib import Path
from unittest.mock import MagicMock


def test_scripted_e2e_run_produces_settlement(tmp_path, monkeypatch):
    """End-to-end: scripted principals → settlement doc, with mocked LLMs for mediator calls."""
    from src.runner import run_scripted_session

    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test")

    def fake_mediator_client():
        m = MagicMock()
        m.messages.create.return_value = MagicMock(
            content=[MagicMock(text='{"settlement_summary": "Both parties agree on mutually acceptable terms.", "why_this": "Mutual benefit.", "issue_rationales": []}')]
        )
        return m

    settlement_md = run_scripted_session(
        scenario_module_name="scenarios.sme_payment",
        session_id="e2e-test",
        base_dir=tmp_path,
        mediator_anthropic_factory=fake_mediator_client,
    )
    assert "SETTLEMENT AGREEMENT" in settlement_md
    assert (tmp_path / "e2e-test" / "session.json").exists()


def test_e2e_phase_3_happy_path_success(tmp_path, monkeypatch):
    """Both scripted principals accept; runner produces Phase3Outcome with status=success."""
    from src.runner import run_scripted_session_with_phase_3

    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test")

    def fake_mediator():
        m = MagicMock()
        m.messages.create.return_value = MagicMock(content=[MagicMock(
            text='{"settlement_summary":"ok","why_this":"ok","issue_rationales":[]}'
        )])
        return m

    outcome = run_scripted_session_with_phase_3(
        scenario_module_name="scenarios.sme_payment",
        session_id="e2e-phase3",
        base_dir=tmp_path,
        mediator_anthropic_factory=fake_mediator,
    )
    assert outcome.status == "success"
    assert outcome.final_proposal is not None
