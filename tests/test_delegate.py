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
