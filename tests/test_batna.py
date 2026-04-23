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
