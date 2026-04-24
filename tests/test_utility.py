import pytest
from pydantic import ValidationError

from src.models import IssueType, OutcomeValue
from src.utility import IssueDefinition, UtilityFunction, ValueMap


def test_issue_definition_round_trips(pence):
    issue = IssueDefinition(
        name="payment_amount",
        type=IssueType.MONETARY_ANCHOR,
        domain=[OutcomeValue.from_raw(0), OutcomeValue.from_raw(6000), OutcomeValue.from_raw(12000)],
        value_map=ValueMap(entries={"0": 0, "6000": pence(6000), "12000": pence(12000)}),
        reservation_value_pence=pence(8500),
    )
    assert issue.value_map.contribution_for("6000") == pence(6000)
    assert issue.value_map.contribution_for("12000") == pence(12000)


def test_value_map_rejects_outcome_not_in_domain():
    vm = ValueMap(entries={"yes": 120000, "no": 0})
    with pytest.raises(KeyError):
        vm.contribution_for("maybe")


def test_utility_function_total_contribution(pence):
    u = UtilityFunction(
        issues=[
            IssueDefinition(
                name="payment_amount",
                type=IssueType.MONETARY_ANCHOR,
                domain=[OutcomeValue.from_raw(0), OutcomeValue.from_raw(8000)],
                value_map=ValueMap(entries={"0": 0, "8000": pence(8000)}),
                reservation_value_pence=pence(6000),
            ),
            IssueDefinition(
                name="reference_letter",
                type=IssueType.DERIVED,
                domain=[OutcomeValue.from_raw("yes"), OutcomeValue.from_raw("no")],
                value_map=ValueMap(entries={"yes": pence(1200), "no": 0}),
                reservation_value_pence=0,
            ),
        ]
    )
    settlement = {"payment_amount": "8000", "reference_letter": "yes"}
    assert u.total_contribution(settlement) == pence(8000) + pence(1200)


def test_utility_function_rejects_float_contributions():
    with pytest.raises(ValidationError):
        ValueMap(entries={"a": 1.5, "b": 0})


def test_value_map_rejects_bool_contributions():
    with pytest.raises(ValidationError):
        ValueMap(entries={"a": True, "b": 0})
    with pytest.raises(ValidationError):
        ValueMap(entries={"a": False, "b": 0})
