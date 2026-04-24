"""Shared Pydantic models for EasyArb.

Keep this module free of dependencies on other src modules so it can be
imported from anywhere without circular-import risk.
"""
from __future__ import annotations

from enum import Enum
from typing import Union

from pydantic import BaseModel, ConfigDict, field_validator


class Party(str, Enum):
    A = "A"
    B = "B"


class IssueType(str, Enum):
    MONETARY_ANCHOR = "monetary_anchor"
    DERIVED = "derived"


class OutcomeValue(BaseModel):
    """An outcome on an issue's discrete domain.

    Stored as a string or int; floats are rejected to prevent silent
    rounding in monetary contexts (see addendum §10.1).
    """
    model_config = ConfigDict(frozen=True)
    raw: Union[str, int]

    @field_validator("raw", mode="before")
    @classmethod
    def _reject_floats(cls, v):
        if isinstance(v, bool):  # bools are ints in Python
            raise ValueError("OutcomeValue must be str or int, got bool")
        if isinstance(v, float):
            raise ValueError("OutcomeValue must be str or int, not float")
        return v

    @classmethod
    def from_raw(cls, raw: Union[str, int]) -> "OutcomeValue":
        return cls(raw=raw)

    def as_key(self) -> str:
        return str(self.raw)


class RejectionCategory(str, Enum):
    PAYMENT_AMOUNT = "payment_amount"
    TIMELINE = "timeline"
    SPECIFIC_CLAUSE = "specific_clause"
    OVERALL_UNACCEPTABLE = "overall_unacceptable"
    OTHER = "other"


class RejectionReason(BaseModel):
    model_config = ConfigDict(frozen=True)
    category: RejectionCategory
    free_text: str


class Proposal(BaseModel):
    """A settlement proposal + accompanying rationale.

    `rationale` is typed as `dict` rather than the `Rationale` Pydantic model
    to keep `models.py` free of any import from `mediator.py`. Callers that
    need the structured form wrap/unwrap via `Rationale.model_validate`.
    """
    model_config = ConfigDict(frozen=True)
    settlement: dict[str, str]
    rationale: dict


class RatificationResponse(BaseModel):
    model_config = ConfigDict(frozen=True)
    verdict: str   # "accept" | "reject" | "terminate"
    rejection_reason: RejectionReason | None = None
