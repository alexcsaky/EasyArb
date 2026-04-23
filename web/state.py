"""WizardSession state — cookie-keyed in-memory store.

Per spec §4.1 / §4.2:
- One WizardSession per cookie UUID.
- Stored in a process-local dict (`_sessions`).
- Per-session asyncio.Lock lives in a sidecar dict (`_session_locks`).
- No on-disk persistence; server restart loses sessions.
"""
from __future__ import annotations

import asyncio
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field


class PartyInputs(BaseModel):
    model_config = ConfigDict(frozen=False)

    party_name: str | None = None
    preferred_payment_pence: int | None = None
    walkaway_payment_pence: int | None = None
    payment_rationale: str | None = None
    timeline_preference: str | None = None
    interest_preference: str | None = None
    written_release_preference: str | None = None
    worth_timeline_pence: int = 0
    worth_interest_pence: int = 0
    worth_release_pence: int = 0
    batna_escalation: str | None = None
    batna_cost_pence: int | None = None
    batna_duration_months: int | None = None
    batna_p_success: float | None = None
    batna_p_collection: float | None = None


class DisputeContext(BaseModel):
    model_config = ConfigDict(frozen=False)

    party_a_name: str
    party_b_name: str
    one_line_summary: str
    disputed_amount_pence: int = Field(ge=1)


class WizardSession(BaseModel):
    model_config = ConfigDict(frozen=False)

    session_id: str
    current_step: int = 1
    active_role: str = "shared"     # "shared" | "party_a" | "party_b" | "sealed"
    dispute_context: DisputeContext | None = None
    party_a_draft: PartyInputs = Field(default_factory=PartyInputs)
    party_b_draft: PartyInputs = Field(default_factory=PartyInputs)
    sealed_party_a: PartyInputs | None = None
    settlement_markdown: str | None = None
    impasse_artefact: str | None = None
    settlement_status: str | None = None


# Process-local stores. Cleared between tests via conftest fixture.
_sessions: dict[str, WizardSession] = {}
_session_locks: dict[str, asyncio.Lock] = {}


def new_session_id() -> str:
    return uuid4().hex


def get_or_create(session_id: str | None) -> WizardSession:
    """Return an existing session by id, or create a new one.

    If `session_id` is None or unknown, a new UUID is minted. Callers are
    responsible for setting the corresponding cookie on the response.
    """
    if session_id and session_id in _sessions:
        return _sessions[session_id]
    sid = session_id or new_session_id()
    session = WizardSession(session_id=sid)
    _sessions[sid] = session
    _session_locks[sid] = asyncio.Lock()
    return session


def get_lock(session_id: str) -> asyncio.Lock:
    if session_id not in _session_locks:
        _session_locks[session_id] = asyncio.Lock()
    return _session_locks[session_id]


def reset_store() -> None:
    """Test helper: clear the module-global session store."""
    _sessions.clear()
    _session_locks.clear()
