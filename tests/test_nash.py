import pytest

from src.models import IssueType, OutcomeValue
from src.nash import GridTooLarge, enumerate_grid
from src.utility import IssueDefinition, ValueMap


def _binary_issue(name: str, a: str, b: str) -> IssueDefinition:
    return IssueDefinition(
        name=name,
        type=IssueType.DERIVED,
        domain=[OutcomeValue.from_raw(a), OutcomeValue.from_raw(b)],
        value_map=ValueMap(entries={a: 0, b: 0}),
        reservation_value_pence=0,
    )


def test_enumerate_two_binary_issues_yields_four_settlements():
    issues = [_binary_issue("x", "yes", "no"), _binary_issue("y", "yes", "no")]
    grid = list(enumerate_grid(issues))
    assert len(grid) == 4
    assert {"x": "yes", "y": "yes"} in grid
    assert {"x": "no", "y": "no"} in grid


def test_enumerate_raises_if_budget_exceeded():
    # 20 issues * 2 values each = 2^20 = 1,048,576 > 500,000 budget.
    issues = [_binary_issue(f"i{k}", "a", "b") for k in range(20)]
    with pytest.raises(GridTooLarge):
        list(enumerate_grid(issues, budget=500_000))


def test_enumerate_budget_parameter_default_is_500k():
    from src.nash import DEFAULT_GRID_BUDGET
    assert DEFAULT_GRID_BUDGET == 500_000


def test_enumerate_raises_eagerly_not_lazily():
    """Budget guard fires on call, not on first iteration."""
    issues = [_binary_issue(f"i{k}", "a", "b") for k in range(20)]   # 2^20 > 500k
    with pytest.raises(GridTooLarge):
        enumerate_grid(issues, budget=500_000)   # note: NOT wrapped in list()
