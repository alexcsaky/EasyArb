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
