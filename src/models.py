"""Shared Pydantic models for EasyArb.

Keep this module free of dependencies on other src modules so it can be
imported from anywhere without circular-import risk.
"""
from __future__ import annotations

from decimal import Decimal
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

    @field_validator("raw")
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
