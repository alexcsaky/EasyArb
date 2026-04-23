import pytest

from src.firewall import (
    FirewallViolation,
    PrivateState,
    assert_no_cross_access,
)


class _DummyDelegate:
    """Minimal stand-in for a Delegate with private state."""
    def __init__(self, party_name: str):
        self.party_name = party_name                        # public
        self._private = PrivateState(owner=party_name, payload={"utility": 12345})


def test_private_state_requires_owner():
    s = PrivateState(owner="A", payload={"x": 1})
    assert s.owner == "A"
    assert s.payload == {"x": 1}


def test_private_state_rejects_wrong_reader():
    s = PrivateState(owner="A", payload={"x": 1})
    assert s.readable_by("A") is True
    assert s.readable_by("B") is False
    with pytest.raises(FirewallViolation):
        s.read_as("B")


def test_assert_no_cross_access_passes_when_delegates_separate():
    a = _DummyDelegate("A")
    b = _DummyDelegate("B")
    assert_no_cross_access(a, b)  # must not raise


def test_assert_no_cross_access_raises_when_leak_present():
    a = _DummyDelegate("A")
    b = _DummyDelegate("B")
    # Simulate a leak: delegate A has a reference to B's private state.
    a._leaked_ref_to_b_private = b._private
    with pytest.raises(FirewallViolation):
        assert_no_cross_access(a, b)
