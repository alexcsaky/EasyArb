"""BATNA: Best Alternative To a Negotiated Agreement.

SPEC.md §4 defines:
    expected_net_recovery = (disputed_amount × P(success) × P(collection))
                            − escalation_costs
                            − monetised_time_costs
                            − monetised_non_financial_costs

All monetary values in **pence** (integer). Probabilities in [0, 1].
Result may be negative (escalation has negative expected value); callers
interpret this appropriately (typically: any settlement is IR for this party).
"""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, field_validator


class BatnaInputs(BaseModel):
    model_config = ConfigDict(frozen=True)

    disputed_amount_pence: int = Field(ge=0)
    p_success: float = Field(ge=0.0, le=1.0)
    p_collection: float = Field(ge=0.0, le=1.0)
    escalation_costs_pence: int = Field(ge=0)
    monetised_time_costs_pence: int = Field(ge=0)
    monetised_non_financial_costs_pence: int = Field(ge=0)

    # mode="before" runs BEFORE pydantic's type coercion, so floats like 1500.0
    # are caught instead of being silently coerced to 1500.
    @field_validator("disputed_amount_pence", "escalation_costs_pence",
                     "monetised_time_costs_pence", "monetised_non_financial_costs_pence",
                     mode="before")
    @classmethod
    def _reject_float(cls, v):
        if isinstance(v, bool):
            raise ValueError("Monetary field must be integer pence, got bool")
        if isinstance(v, float):
            raise ValueError("Monetary field must be integer pence, not float")
        return v


def compute_batna(inputs: BatnaInputs) -> int:
    """Return the BATNA expected value in pence."""
    expected_recovery = int(round(
        inputs.disputed_amount_pence * inputs.p_success * inputs.p_collection
    ))
    return (
        expected_recovery
        - inputs.escalation_costs_pence
        - inputs.monetised_time_costs_pence
        - inputs.monetised_non_financial_costs_pence
    )
