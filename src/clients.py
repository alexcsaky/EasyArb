"""Role-scoped Anthropic client instances (addendum D4 Layer 2).

Five role clients: delegate_a, delegate_b, mediator, persona_a, persona_b.
Each has its own `system_prompt_base` string. All share one API key.

Keeping them distinct instances is an audit affordance, not a security
boundary (the Anthropic API is stateless per call).
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from enum import Enum
from typing import Any

from anthropic import Anthropic


class Role(str, Enum):
    DELEGATE_A = "delegate_a"
    DELEGATE_B = "delegate_b"
    MEDIATOR = "mediator"
    PERSONA_A = "persona_a"
    PERSONA_B = "persona_b"


_SYSTEM_PROMPT_BASE = {
    Role.DELEGATE_A: "You are Delegate A, a neutral agent representing Party A in a dispute. Follow your elicitation protocol exactly. Never reveal Party B's information (you do not have access to it).",
    Role.DELEGATE_B: "You are Delegate B, a neutral agent representing Party B in a dispute. Follow your elicitation protocol exactly. Never reveal Party A's information (you do not have access to it).",
    Role.MEDIATOR: "You are the Mediator, a neutral component in a dispute-resolution system. Your job is to help both parties find a settlement that both prefer to their alternatives. Never disclose private values of either party; generate rationale only at the joint-principle level.",
    Role.PERSONA_A: "You are Party A in a commercial dispute. Respond as the principal described in your persona prompt. Never reveal information not in your persona.",
    Role.PERSONA_B: "You are Party B in a commercial dispute. Respond as the principal described in your persona prompt. Never reveal information not in your persona.",
}


@dataclass
class RoleClient:
    role: Role
    anthropic: Any  # anthropic.Anthropic or a mock
    system_prompt_base: str


class _RoleClients:
    _cache: dict[Role, RoleClient] = {}

    @classmethod
    def build(cls, role: Role) -> RoleClient:
        if role in cls._cache:
            return cls._cache[role]
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            raise RuntimeError(
                "ANTHROPIC_API_KEY environment variable is not set; cannot build RoleClient"
            )
        client = RoleClient(
            role=role,
            anthropic=Anthropic(api_key=api_key),
            system_prompt_base=_SYSTEM_PROMPT_BASE[role],
        )
        cls._cache[role] = client
        return client

    @classmethod
    def reset_cache(cls) -> None:
        """Test helper: clear cached clients to force rebuild."""
        cls._cache.clear()


def get_client_for_role(role: Role) -> RoleClient:
    return _RoleClients.build(role)
