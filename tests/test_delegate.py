import pytest

from src.delegate import Delegate, DelegateSubmission
from src.firewall import FirewallViolation, assert_no_cross_access
from src.models import Party


def test_delegate_starts_without_submission():
    d = Delegate(party=Party.A)
    assert d.party is Party.A
    assert d.submission_status == "not_started"
    assert d.as_submission() is None


def test_delegate_accepts_complete_elicitation(pence, monkeypatch):
    d = Delegate(party=Party.A)
    d.set_utility_json({"issues": []})                 # stub: elicitation result
    d.set_batna_pence(pence(3000))
    d.mark_submitted()
    sub = d.as_submission()
    assert isinstance(sub, DelegateSubmission)
    assert sub.party is Party.A
    assert sub.batna_pence == pence(3000)


def test_delegate_refuses_submission_without_utility_or_batna():
    d = Delegate(party=Party.A)
    with pytest.raises(RuntimeError, match="utility"):
        d.mark_submitted()


def test_two_delegates_do_not_cross_reference():
    a = Delegate(party=Party.A)
    b = Delegate(party=Party.B)
    assert_no_cross_access(a, b)  # must not raise


def test_firewall_catches_simulated_leak():
    a = Delegate(party=Party.A)
    b = Delegate(party=Party.B)
    # Simulate a bug: delegate A holds a direct reference to B's private state.
    from src.firewall import PrivateState
    a._leaked = PrivateState(owner="B", payload={"utility": 999})
    with pytest.raises(FirewallViolation):
        assert_no_cross_access(a, b)


# ---------------------------------------------------------------------------
# Preference elicitation (LLM-driven)
# ---------------------------------------------------------------------------
import json
from unittest.mock import MagicMock

from src.clients import Role, RoleClient
from src.delegate import elicit_preferences
from src.models import IssueType
from src.utility import UtilityFunction


def _make_fake_client(reply: str) -> RoleClient:
    fake_anthropic = MagicMock()
    fake_anthropic.messages.create.return_value = MagicMock(content=[MagicMock(text=reply)])
    return RoleClient(role=Role.DELEGATE_A, anthropic=fake_anthropic, system_prompt_base="x")


def test_elicit_preferences_returns_validated_utility(pence):
    reply = json.dumps({
        "issues": [
            {
                "name": "payment_amount",
                "type": "monetary_anchor",
                "domain": ["0", "6000", "12000"],
                "value_map": {"0": 0, "6000": pence(6000), "12000": pence(12000)},
                "reservation_value_pence": pence(8500),
            }
        ]
    })
    client = _make_fake_client(reply)
    issues_spec = [{"name": "payment_amount", "type": "monetary_anchor",
                    "domain": ["0", "6000", "12000"]}]
    result = elicit_preferences(client, issues_spec=issues_spec, transcript=[])
    assert isinstance(result, UtilityFunction)
    assert len(result.issues) == 1
    assert result.issues[0].name == "payment_amount"
    assert result.issues[0].type is IssueType.MONETARY_ANCHOR


def test_elicit_preferences_retries_on_invalid_schema():
    bad = '{"issues": "not-a-list"}'
    good = json.dumps({"issues": []})
    fake_anthropic = MagicMock()
    fake_anthropic.messages.create.side_effect = [
        MagicMock(content=[MagicMock(text=bad)]),
        MagicMock(content=[MagicMock(text=good)]),
    ]
    client = RoleClient(role=Role.DELEGATE_A, anthropic=fake_anthropic, system_prompt_base="x")
    result = elicit_preferences(client, issues_spec=[], transcript=[])
    assert isinstance(result, UtilityFunction)
    assert fake_anthropic.messages.create.call_count == 2


# ---------------------------------------------------------------------------
# present_proposal tests
# ---------------------------------------------------------------------------
from src.models import Proposal, RatificationResponse, RejectionCategory
from src.principal import Principal, QuestionIntent, ScriptedBackend, ScriptedReplies


def _scripted_principal(replies: dict) -> Principal:
    return Principal(backend=ScriptedBackend(
        replies=ScriptedReplies(entries=replies, fallback="...")
    ))


def _empty_rationale_dict() -> dict:
    return {"settlement_summary": "OK", "why_this": "OK", "issue_rationales": []}


def test_delegate_accept_path(pence):
    d = Delegate(party=Party.A)
    proposal = Proposal(
        settlement={"payment_amount": "8500"},
        rationale=_empty_rationale_dict(),
    )
    principal = _scripted_principal({QuestionIntent.RATIFY_PROPOSAL: "accept"})
    response = d.present_proposal(proposal, principal)
    assert response.verdict == "accept"
    assert response.rejection_reason is None


def test_delegate_reject_with_structured_reason(pence):
    d = Delegate(party=Party.A)
    proposal = Proposal(
        settlement={"payment_amount": "7000"},
        rationale=_empty_rationale_dict(),
    )
    principal = _scripted_principal({
        QuestionIntent.RATIFY_PROPOSAL: "reject",
        QuestionIntent.REJECT_REASON: "payment_amount: too low. I need at least 9000.",
    })
    response = d.present_proposal(proposal, principal)
    assert response.verdict == "reject"
    assert response.rejection_reason is not None
    assert response.rejection_reason.category is RejectionCategory.PAYMENT_AMOUNT
    assert "9000" in response.rejection_reason.free_text


def test_delegate_terminate_path(pence):
    d = Delegate(party=Party.A)
    proposal = Proposal(settlement={}, rationale={"settlement_summary": "", "why_this": "", "issue_rationales": []})
    principal = _scripted_principal({QuestionIntent.RATIFY_PROPOSAL: "terminate"})
    response = d.present_proposal(proposal, principal)
    assert response.verdict == "terminate"
