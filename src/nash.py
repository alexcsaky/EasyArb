"""Nash bargaining: grid enumeration, Pareto filter, Nash product selection.

Addendum §6 (D6) specifies:
- Grid budget: 500,000 settlements.
- Pareto filter uses two-party sort + scan (O(N log N)).
"""
from __future__ import annotations

from itertools import product
from typing import Iterator

from src.utility import IssueDefinition


DEFAULT_GRID_BUDGET = 500_000


class GridTooLarge(Exception):
    """Raised when the enumerated grid exceeds the configured budget."""


def enumerate_grid(
    issues: list[IssueDefinition],
    budget: int = DEFAULT_GRID_BUDGET,
) -> Iterator[dict[str, str]]:
    """Yield every settlement (as dict of issue_name -> outcome_key) in the grid.

    Checks projected size against `budget` EAGERLY on call; raises GridTooLarge
    at call time (not at first iteration) if exceeded.
    """
    size = 1
    for issue in issues:
        size *= len(issue.domain)
    if size > budget:
        raise GridTooLarge(
            f"Grid size {size} exceeds budget {budget}; "
            f"{len(issues)} issues, domains {[len(i.domain) for i in issues]}"
        )
    return _enumerate_grid_iter(issues)


def _enumerate_grid_iter(issues: list[IssueDefinition]) -> Iterator[dict[str, str]]:
    domains = [[v.as_key() for v in issue.domain] for issue in issues]
    names = [issue.name for issue in issues]
    for combo in product(*domains):
        yield dict(zip(names, combo, strict=True))
