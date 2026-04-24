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

import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from src._parse import extract_json
from src.clients import RoleClient


MAX_ELICITATION_RETRIES = 3

_BATNA_PROMPT_PATH = Path(__file__).parent.parent / "prompts" / "delegate_batna.md"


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


# ---------------------------------------------------------------------------
# LLM-driven BATNA elicitation
# ---------------------------------------------------------------------------


def _load_prompt(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def elicit_batna(
    client: RoleClient,
    dispute_context: dict,
    transcript: list[dict],
) -> BatnaInputs:
    """Drive an LLM-mediated BATNA elicitation and return validated BatnaInputs.

    Retries up to MAX_ELICITATION_RETRIES on schema violations. Each retry
    appends the assistant's prior reply AND a corrective user message so the
    conversation alternates user/assistant as the Anthropic API requires.
    """
    prompt = _load_prompt(_BATNA_PROMPT_PATH)
    filled = prompt.replace("{{dispute_context}}", json.dumps(dispute_context)) \
                   .replace("{{conversation_so_far}}", json.dumps(transcript))
    messages: list[dict] = [{"role": "user", "content": filled}]
    last_error: Exception | None = None
    for attempt in range(MAX_ELICITATION_RETRIES):
        response = client.anthropic.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=2048,
            system=client.system_prompt_base,
            messages=messages,
        )
        text = response.content[0].text
        # Always record the assistant turn so retries alternate user/assistant.
        messages.append({"role": "assistant", "content": text})
        try:
            data = extract_json(text)
        except json.JSONDecodeError as e:
            last_error = ValueError(f"LLM returned invalid JSON on attempt {attempt+1}: {e}")
            messages.append({"role": "user", "content": "Your previous reply was not valid JSON. Return only the JSON object, no prose, no code fences."})
            continue
        try:
            return BatnaInputs(**{k: v for k, v in data.items() if k != "reasoning"})
        except ValidationError as e:
            last_error = e
            messages.append({
                "role": "user",
                "content": f"Your JSON did not match the schema: {e}. Correct and return only the JSON."
            })
    raise ValueError(f"Did not produce a valid BATNA after {MAX_ELICITATION_RETRIES} attempts: {last_error}")
