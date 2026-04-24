"""Persona definitions for LLM-driven principal backends (addendum D1).

A `PersonaDefinition` is consumed by:
- `PersonaBackend` (in principal.py, Chunk 3): LLM call that acts as the
  principal, using the persona prompt as its ground truth.
- `ScriptedBackend` (in principal.py, Chunk 3): deterministic replay that
  ignores the persona and uses a separate `ScriptedReplies` dict. But the
  scenario module still declares the persona alongside the replies.

Monetary fields are in pence (integer).
"""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class StatedInterest(BaseModel):
    model_config = ConfigDict(frozen=True)

    issue_name: str
    preferred_outcome: str
    worth_in_pence: int = Field(ge=0)


class LatentInterest(BaseModel):
    model_config = ConfigDict(frozen=True)

    issue_name: str
    description: str
    worth_in_pence: int = Field(ge=0)
    reveal_if_probed: bool = True


class BATNADrivers(BaseModel):
    model_config = ConfigDict(frozen=True)

    escalation_option: str             # e.g. "small_claims", "arbitration", "none"
    cost_estimate_pence: int = Field(ge=0)
    duration_months: int = Field(ge=0)
    p_success: float = Field(ge=0.0, le=1.0)
    p_collection: float = Field(ge=0.0, le=1.0)


class PersonaDefinition(BaseModel):
    model_config = ConfigDict(frozen=True)

    party_name: str = Field(min_length=1)
    company_name: str | None = None
    background: str = Field(min_length=10)   # at least a sentence
    stated_interests: list[StatedInterest]
    latent_interests: list[LatentInterest]
    batna_drivers: BATNADrivers
    communication_style: str = Field(min_length=1)
