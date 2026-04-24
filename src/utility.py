"""Utility function representation.

All monetary values are stored as **integer pence** (never float).
Per addendum D2, utility is £-denominated; the value_map entries are
£-contributions stored in pence. The `weight` field from SPEC §5.2 is
intentionally absent — it is a derived display quantity, not an input.

Neutrality convention (addendum D3): contribution 0 = baseline.
"""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, field_validator

from src.models import IssueType, OutcomeValue


class ValueMap(BaseModel):
    """Mapping from outcome-as-string-key to £-contribution in pence."""
    model_config = ConfigDict(frozen=True)
    entries: dict[str, int]

    @field_validator("entries", mode="before")
    @classmethod
    def _reject_float_values(cls, v: dict):
        for key, val in v.items():
            if isinstance(val, bool) or not isinstance(val, int):
                raise ValueError(
                    f"ValueMap.entries['{key}'] must be int pence, got {type(val).__name__}"
                )
        return v

    def contribution_for(self, outcome_key: str) -> int:
        if outcome_key not in self.entries:
            raise KeyError(f"Outcome '{outcome_key}' not in value_map")
        return self.entries[outcome_key]


class IssueDefinition(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    type: IssueType
    domain: list[OutcomeValue]
    value_map: ValueMap
    reservation_value_pence: int


class UtilityFunction(BaseModel):
    model_config = ConfigDict(frozen=True)

    issues: list[IssueDefinition]

    def total_contribution(self, settlement: dict[str, str]) -> int:
        """Total £-contribution (in pence) for a settlement.

        `settlement` maps issue_name -> outcome_key (str).
        """
        total = 0
        for issue in self.issues:
            key = settlement[issue.name]
            total += issue.value_map.contribution_for(key)
        return total

    def issue_by_name(self, name: str) -> IssueDefinition:
        for issue in self.issues:
            if issue.name == name:
                return issue
        raise KeyError(f"No issue named '{name}' in utility function")
