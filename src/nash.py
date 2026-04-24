"""Nash bargaining: grid enumeration, Pareto filter, Nash product selection.

Addendum §6 (D6) specifies:
- Grid budget: 500,000 settlements.
- Pareto filter uses two-party sort + scan (O(N log N)).
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import product
from typing import Iterator

from src.models import IssueType, OutcomeValue
from src.utility import IssueDefinition, ValueMap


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


def _coarsen_monetary_anchor(issue: IssueDefinition) -> IssueDefinition:
    """Double the step size of a monetary-anchor issue by keeping every other domain entry.

    Endpoints: the first and last entries of the original domain are always preserved
    (so the settlement range stays the same under coarsening). When the original domain
    has odd length with a uniform step (the SME scenario's case: 25 → 13 → 7 values),
    `[::2]` naturally preserves the last entry and the new step is exactly 2× the old.
    When the original length is even, `[::2]` drops the last entry, so we append it
    back. This preserves the range at the cost of a non-uniform final gap — acceptable
    for the mediator (utility is defined on discrete keys, not continuous interpolation).
    """
    if issue.type != IssueType.MONETARY_ANCHOR:
        raise ValueError("Can only coarsen MONETARY_ANCHOR issues")
    if len(issue.domain) <= 2:
        raise ValueError("Monetary anchor domain already at minimum (<= 2 values)")

    new_domain = list(issue.domain[::2])
    if issue.domain[-1] not in new_domain:
        new_domain.append(issue.domain[-1])
    new_keys = {v.as_key() for v in new_domain}
    new_entries = {k: v for k, v in issue.value_map.entries.items() if k in new_keys}
    return IssueDefinition(
        name=issue.name,
        type=issue.type,
        domain=new_domain,
        value_map=ValueMap(entries=new_entries),
        reservation_value_pence=issue.reservation_value_pence,
    )


def coarsen_until_budget_fits(
    issues: list[IssueDefinition],
    budget: int = DEFAULT_GRID_BUDGET,
) -> tuple[list[IssueDefinition], list[dict]]:
    """Iteratively coarsen the monetary-anchor issue until grid size <= budget.

    Returns (coarsened_issues, events) where events is a list of logged
    coarsening events of shape {"issue": name, "old_size": n, "new_size": m}.
    Raises GridTooLarge if the anchor cannot be coarsened enough.
    """

    def grid_size(lst: list[IssueDefinition]) -> int:
        size = 1
        for i in lst:
            size *= len(i.domain)
        return size

    events: list[dict] = []
    current = list(issues)
    size = grid_size(current)
    if size <= budget:
        return current, events

    # Find the monetary-anchor issue.
    anchor_index = next(
        (idx for idx, i in enumerate(current) if i.type == IssueType.MONETARY_ANCHOR),
        None,
    )
    if anchor_index is None:
        raise GridTooLarge(
            f"Grid size {size} exceeds budget {budget} and no MONETARY_ANCHOR issue to coarsen"
        )

    while grid_size(current) > budget:
        old_issue = current[anchor_index]
        if len(old_issue.domain) <= 2:
            raise GridTooLarge(
                f"Grid size {grid_size(current)} exceeds budget {budget} "
                f"and monetary anchor already at minimum domain size"
            )
        new_issue = _coarsen_monetary_anchor(old_issue)
        events.append({
            "issue": old_issue.name,
            "old_size": len(old_issue.domain),
            "new_size": len(new_issue.domain),
        })
        current[anchor_index] = new_issue
    return current, events


@dataclass(frozen=True)
class SensitivityReport:
    original_settlement: dict[str, str]
    perturbations_tested: int
    stable: bool
    flipped_under: list[str]   # descriptions of perturbations that changed the winner


def _perturb_utility(u: "UtilityFunction", factor: float) -> "UtilityFunction":
    """Return a UtilityFunction with every value_map entry scaled by `factor`.

    Rounding: contributions stay integer pence via int(round(...)).
    """
    from src.utility import IssueDefinition, UtilityFunction, ValueMap

    new_issues: list[IssueDefinition] = []
    for issue in u.issues:
        new_entries = {
            k: int(round(v * factor))
            for k, v in issue.value_map.entries.items()
        }
        new_issues.append(
            IssueDefinition(
                name=issue.name,
                type=issue.type,
                domain=issue.domain,
                value_map=ValueMap(entries=new_entries),
                reservation_value_pence=issue.reservation_value_pence,
            )
        )
    return UtilityFunction(issues=new_issues)


def sensitivity_analysis(
    result: NashResult,
    settlements: list[dict[str, str]],
    u_a: "UtilityFunction",
    u_b: "UtilityFunction",
    batna_a: int,
    batna_b: int,
) -> SensitivityReport:
    """Perturb each party's utility by ±10% and check whether the winner flips."""
    flipped: list[str] = []
    scenarios = [
        ("u_a +10%", _perturb_utility(u_a, 1.10), u_b),
        ("u_a -10%", _perturb_utility(u_a, 0.90), u_b),
        ("u_b +10%", u_a, _perturb_utility(u_b, 1.10)),
        ("u_b -10%", u_a, _perturb_utility(u_b, 0.90)),
    ]
    for name, ua, ub in scenarios:
        r = nash_bargain(settlements, ua, ub, batna_a, batna_b)
        if r is None or r.settlement != result.settlement:
            flipped.append(name)
    return SensitivityReport(
        original_settlement=result.settlement,
        perturbations_tested=len(scenarios),
        stable=(len(flipped) == 0),
        flipped_under=flipped,
    )
