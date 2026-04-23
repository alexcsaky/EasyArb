"""Code-level firewall primitives (addendum D4 Layer 1).

Provides:
- `PrivateState`: owner-tagged container for per-party private data.
- `FirewallViolation`: exception for cross-party access attempts.
- `assert_no_cross_access(a, b)`: test helper that walks object graphs
  and raises if `a` holds any reference to a PrivateState owned by `b`
  (or vice versa).

This module contains NO LLM code and makes no network calls.
"""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict


class FirewallViolation(Exception):
    """Raised when one party attempts to access another party's private state."""


class PrivateState(BaseModel):
    """Owner-tagged private state. The owner is a party identifier string ('A' or 'B')."""
    model_config = ConfigDict(arbitrary_types_allowed=True)

    owner: str
    payload: dict[str, Any]

    def readable_by(self, reader: str) -> bool:
        return reader == self.owner

    def read_as(self, reader: str) -> dict[str, Any]:
        if not self.readable_by(reader):
            raise FirewallViolation(
                f"Party '{reader}' attempted to read PrivateState owned by '{self.owner}'"
            )
        return self.payload


def _walk_object(obj: Any, seen: set[int]) -> list[PrivateState]:
    """Return every PrivateState reachable from `obj` via attribute/dict/list traversal."""
    if id(obj) in seen:
        return []
    seen.add(id(obj))
    found: list[PrivateState] = []
    if isinstance(obj, PrivateState):
        found.append(obj)
        return found
    if isinstance(obj, dict):
        for v in obj.values():
            found.extend(_walk_object(v, seen))
        return found
    if isinstance(obj, (list, tuple, set)):
        for item in obj:
            found.extend(_walk_object(item, seen))
        return found
    attrs = getattr(obj, "__dict__", None)
    if attrs:
        for v in attrs.values():
            found.extend(_walk_object(v, seen))
    return found


def assert_no_cross_access(delegate_a: Any, delegate_b: Any) -> None:
    """Raise FirewallViolation if either delegate holds a reference to the other's PrivateState."""
    a_states = _walk_object(delegate_a, set())
    b_states = _walk_object(delegate_b, set())

    for state in a_states:
        if state.owner not in ("A",):
            raise FirewallViolation(
                f"Delegate A reaches PrivateState owned by '{state.owner}'"
            )
    for state in b_states:
        if state.owner not in ("B",):
            raise FirewallViolation(
                f"Delegate B reaches PrivateState owned by '{state.owner}'"
            )
