"""Nash bargaining: grid enumeration, Pareto filter, Nash product selection.

Addendum §6 (D6) specifies:
- Grid budget: 500,000 settlements.
- Pareto filter uses two-party sort + scan (O(N log N)).
"""
from __future__ import annotations

from dataclasses import dataclass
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


def pareto_frontier(
    settlements: list[dict[str, str]],
    u_a: "UtilityFunction",
    u_b: "UtilityFunction",
) -> list[dict[str, str]]:
    """Return the Pareto-efficient subset of `settlements`.

    Algorithm (addendum §6): sort descending by u_A; within equal u_A, sort
    descending by u_B; scan once tracking running max u_B seen so far;
    any settlement whose u_B is strictly less than the running max is
    dominated.
    """
    from src.utility import UtilityFunction  # local to avoid circular issues

    scored = [
        (u_a.total_contribution(s), u_b.total_contribution(s), s)
        for s in settlements
    ]
    # Descending by u_A, then descending by u_B for tie stability.
    scored.sort(key=lambda t: (-t[0], -t[1]))

    frontier: list[dict[str, str]] = []
    running_max_b = None
    for ua, ub, s in scored:
        if running_max_b is None or ub >= running_max_b:
            frontier.append(s)
            running_max_b = ub
    return frontier


@dataclass(frozen=True)
class NashResult:
    settlement: dict[str, str]
    u_a: int
    u_b: int
    batna_a: int
    batna_b: int
    nash_product: int          # (u_a - batna_a) * (u_b - batna_b), in pence^2
    ir_set: list[dict[str, str]]
    pareto_ir_set: list[dict[str, str]]
    low_gain_flag: bool        # True if either party's gain is < 20% of their preference range


def individually_rational(
    settlements: list[dict[str, str]],
    u_a: "UtilityFunction",
    u_b: "UtilityFunction",
    batna_a: int,
    batna_b: int,
) -> list[dict[str, str]]:
    return [
        s for s in settlements
        if u_a.total_contribution(s) >= batna_a and u_b.total_contribution(s) >= batna_b
    ]


def _preference_range(u: "UtilityFunction", settlements: list[dict[str, str]]) -> int:
    """The gap between the max and min total contribution over the given settlements."""
    if not settlements:
        return 0
    scores = [u.total_contribution(s) for s in settlements]
    return max(scores) - min(scores)


def nash_bargain(
    settlements: list[dict[str, str]],
    u_a: "UtilityFunction",
    u_b: "UtilityFunction",
    batna_a: int,
    batna_b: int,
) -> NashResult | None:
    ir = individually_rational(settlements, u_a, u_b, batna_a, batna_b)
    if not ir:
        return None
    pareto_ir = pareto_frontier(ir, u_a, u_b)
    if not pareto_ir:
        return None

    best: tuple[int, dict[str, str]] | None = None
    for s in pareto_ir:
        gain_a = u_a.total_contribution(s) - batna_a
        gain_b = u_b.total_contribution(s) - batna_b
        product = gain_a * gain_b
        if best is None or product > best[0]:
            best = (product, s)
    assert best is not None

    chosen_product, chosen = best
    chosen_ua = u_a.total_contribution(chosen)
    chosen_ub = u_b.total_contribution(chosen)
    range_a = _preference_range(u_a, settlements)
    range_b = _preference_range(u_b, settlements)
    gain_a = chosen_ua - batna_a
    gain_b = chosen_ub - batna_b
    low_gain = (
        (range_a > 0 and gain_a * 5 < range_a)  # gain < 20% of range_a
        or (range_b > 0 and gain_b * 5 < range_b)
    )
    return NashResult(
        settlement=chosen,
        u_a=chosen_ua,
        u_b=chosen_ub,
        batna_a=batna_a,
        batna_b=batna_b,
        nash_product=chosen_product,
        ir_set=ir,
        pareto_ir_set=pareto_ir,
        low_gain_flag=low_gain,
    )
