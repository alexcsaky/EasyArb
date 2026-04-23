import pytest

from src.principal import (
    Principal,
    QuestionIntent,
    ScriptedBackend,
    ScriptedReplies,
)


def test_question_intent_enum_members_present():
    expected = {
        "ASK_DISPUTE_FACTS",
        "ASK_PREFERRED_PAYMENT",
        "ASK_WALKAWAY_PAYMENT",
        "ASK_WTP_FOR_ISSUE",
        "ASK_BATNA_PARAMS",
        "VALIDATE_SCENARIO",
        "PHASE2_INTEREST_CHECK",
        "RATIFY_PROPOSAL",
        "REJECT_REASON",
        "RE_VERIFY_WEIGHTS",
    }
    assert expected <= {m.name for m in QuestionIntent}


def test_scripted_backend_returns_keyed_reply():
    replies = ScriptedReplies(
        entries={
            QuestionIntent.ASK_DISPUTE_FACTS: "We completed the project; they paid 6000 of 18000.",
            QuestionIntent.ASK_PREFERRED_PAYMENT: "12000",
        },
        fallback="I don't have a detailed answer for that.",
    )
    backend = ScriptedBackend(replies=replies)
    assert backend.respond("anything", QuestionIntent.ASK_PREFERRED_PAYMENT) == "12000"
    assert backend.respond("tell me facts", QuestionIntent.ASK_DISPUTE_FACTS).startswith("We completed")


def test_scripted_backend_uses_fallback():
    replies = ScriptedReplies(entries={}, fallback="I don't know.")
    backend = ScriptedBackend(replies=replies)
    assert backend.respond("what?", QuestionIntent.VALIDATE_SCENARIO) == "I don't know."


def test_principal_respond_routes_through_backend():
    replies = ScriptedReplies(
        entries={QuestionIntent.RATIFY_PROPOSAL: "accept"},
        fallback="...",
    )
    p = Principal(backend=ScriptedBackend(replies=replies))
    assert p.respond("Do you accept?", QuestionIntent.RATIFY_PROPOSAL) == "accept"


# ---------------------------------------------------------------------------
# PersonaBackend tests
# ---------------------------------------------------------------------------
from unittest.mock import MagicMock

from src.clients import Role, RoleClient
from src.personas import (
    BATNADrivers,
    LatentInterest,
    PersonaDefinition,
    StatedInterest,
)
from src.principal import PersonaBackend


def _sample_persona(pence) -> PersonaDefinition:
    return PersonaDefinition(
        party_name="Alpha",
        background="We did the work and have been paid half. We want the remaining 12000.",
        stated_interests=[
            StatedInterest(issue_name="payment_amount", preferred_outcome="12000", worth_in_pence=pence(12000))
        ],
        latent_interests=[
            LatentInterest(issue_name="continued_retainer", description="Retainer restart.", worth_in_pence=pence(3000))
        ],
        batna_drivers=BATNADrivers(
            escalation_option="small_claims",
            cost_estimate_pence=pence(2000),
            duration_months=6,
            p_success=0.7,
            p_collection=0.9,
        ),
        communication_style="Direct and numeric.",
    )


def _fake_client_with_reply(text: str) -> RoleClient:
    fake_anthropic = MagicMock()
    fake_anthropic.messages.create.return_value = MagicMock(content=[MagicMock(text=text)])
    return RoleClient(role=Role.PERSONA_A, anthropic=fake_anthropic, system_prompt_base="x")


def test_persona_backend_returns_llm_reply(pence):
    client = _fake_client_with_reply("I want the full 12000 settled this month.")
    backend = PersonaBackend(client=client, persona=_sample_persona(pence))
    reply = backend.respond("What payment do you want?", QuestionIntent.ASK_PREFERRED_PAYMENT)
    assert reply == "I want the full 12000 settled this month."


def test_persona_backend_sends_intent_and_question_in_prompt(pence):
    client = _fake_client_with_reply("ok")
    backend = PersonaBackend(client=client, persona=_sample_persona(pence))
    backend.respond("Do you accept?", QuestionIntent.RATIFY_PROPOSAL)
    sent_messages = client.anthropic.messages.create.call_args.kwargs["messages"]
    user_content = sent_messages[0]["content"]
    assert "Do you accept?" in user_content
    assert "ratify_proposal" in user_content
