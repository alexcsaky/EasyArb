import pytest
from pydantic import ValidationError

from src.batna import BatnaInputs, compute_batna


def test_batna_computation_matches_spec_formula(pence):
    inputs = BatnaInputs(
        disputed_amount_pence=pence(12000),
        p_success=0.7,
        p_collection=0.9,
        escalation_costs_pence=pence(2000),
        monetised_time_costs_pence=pence(1500),
        monetised_non_financial_costs_pence=pence(500),
    )
    # In £: disputed * p_s * p_c − costs = 12000*0.7*0.9 − (2000+1500+500) = 7560 − 4000 = 3560.
    # In pence (×100): 1_200_000 * 0.63 − 400_000 = 756_000 − 400_000 = 356_000.
    expected = int(round(pence(12000) * 0.7 * 0.9)) - pence(2000) - pence(1500) - pence(500)
    assert compute_batna(inputs) == expected
    assert compute_batna(inputs) == 356_000


def test_batna_rejects_probability_out_of_range():
    with pytest.raises(ValidationError):
        BatnaInputs(
            disputed_amount_pence=1_000_000,
            p_success=1.5,  # invalid
            p_collection=0.9,
            escalation_costs_pence=0,
            monetised_time_costs_pence=0,
            monetised_non_financial_costs_pence=0,
        )


def test_batna_rejects_negative_disputed_amount():
    with pytest.raises(ValidationError):
        BatnaInputs(
            disputed_amount_pence=-100,
            p_success=0.5,
            p_collection=0.5,
            escalation_costs_pence=0,
            monetised_time_costs_pence=0,
            monetised_non_financial_costs_pence=0,
        )


def test_batna_rejects_float_pence_values():
    # mode="before" catches floats before Pydantic coerces them to int.
    with pytest.raises(ValidationError):
        BatnaInputs(
            disputed_amount_pence=1500.0,
            p_success=0.5,
            p_collection=0.5,
            escalation_costs_pence=0,
            monetised_time_costs_pence=0,
            monetised_non_financial_costs_pence=0,
        )


def test_batna_allows_zero_and_floors_at_negative(pence):
    # If costs exceed expected recovery, BATNA is negative — that is allowed
    # (it means escalation has negative expected value; IR filtering is easier on the party).
    inputs = BatnaInputs(
        disputed_amount_pence=pence(1000),
        p_success=0.5,
        p_collection=0.5,
        escalation_costs_pence=pence(10_000),
        monetised_time_costs_pence=0,
        monetised_non_financial_costs_pence=0,
    )
    result = compute_batna(inputs)
    assert result < 0  # negative BATNA is allowed


# ---------------------------------------------------------------------------
# LLM-driven elicitation tests
# ---------------------------------------------------------------------------
from unittest.mock import MagicMock

from src.batna import elicit_batna
from src.clients import Role, RoleClient


def _make_fake_client(json_reply: str) -> RoleClient:
    """Build a RoleClient whose anthropic.messages.create returns canned JSON."""
    fake_anthropic = MagicMock()
    fake_response = MagicMock()
    fake_response.content = [MagicMock(text=json_reply)]
    fake_anthropic.messages.create.return_value = fake_response
    return RoleClient(role=Role.DELEGATE_A, anthropic=fake_anthropic, system_prompt_base="x")


def test_elicit_batna_parses_llm_output(pence):
    reply = '{"disputed_amount_pence": 1200000, "p_success": 0.7, "p_collection": 0.9, "escalation_costs_pence": 200000, "monetised_time_costs_pence": 150000, "monetised_non_financial_costs_pence": 50000, "reasoning": "Small claims, likely win."}'
    client = _make_fake_client(reply)
    result = elicit_batna(client, dispute_context={"summary": "..."}, transcript=[])
    assert isinstance(result, BatnaInputs)
    assert result.disputed_amount_pence == 1200000
    assert result.p_success == 0.7


def test_elicit_batna_raises_on_invalid_json():
    client = _make_fake_client("not json at all")
    with pytest.raises(ValueError, match="valid BATNA"):
        elicit_batna(client, dispute_context={}, transcript=[])


def test_elicit_batna_retries_on_schema_violation_up_to_three_times():
    bad = '{"disputed_amount_pence": "not-an-int", "p_success": 0.5, "p_collection": 0.5, "escalation_costs_pence": 0, "monetised_time_costs_pence": 0, "monetised_non_financial_costs_pence": 0, "reasoning": "x"}'
    good = '{"disputed_amount_pence": 1000, "p_success": 0.5, "p_collection": 0.5, "escalation_costs_pence": 0, "monetised_time_costs_pence": 0, "monetised_non_financial_costs_pence": 0, "reasoning": "x"}'
    fake_anthropic = MagicMock()
    responses = [
        MagicMock(content=[MagicMock(text=bad)]),
        MagicMock(content=[MagicMock(text=bad)]),
        MagicMock(content=[MagicMock(text=good)]),
    ]
    fake_anthropic.messages.create.side_effect = responses
    client = RoleClient(role=Role.DELEGATE_A, anthropic=fake_anthropic, system_prompt_base="x")
    result = elicit_batna(client, dispute_context={}, transcript=[])
    assert result.disputed_amount_pence == 1000
    assert fake_anthropic.messages.create.call_count == 3


def test_elicit_batna_raises_after_three_invalid_retries():
    bad = '{"disputed_amount_pence": "nope"}'
    fake_anthropic = MagicMock()
    fake_anthropic.messages.create.return_value = MagicMock(content=[MagicMock(text=bad)])
    client = RoleClient(role=Role.DELEGATE_A, anthropic=fake_anthropic, system_prompt_base="x")
    with pytest.raises(ValueError, match="valid BATNA"):
        elicit_batna(client, dispute_context={}, transcript=[])
    assert fake_anthropic.messages.create.call_count == 3
