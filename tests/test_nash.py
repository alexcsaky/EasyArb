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


from src.nash import pareto_frontier
from src.utility import UtilityFunction


def _utility_from_scalar(name: str, points: dict[str, int]) -> UtilityFunction:
    """Build a single-issue utility function for testing."""
    from src.models import IssueType, OutcomeValue
    from src.utility import IssueDefinition, ValueMap

    domain = [OutcomeValue.from_raw(k) for k in points]
    return UtilityFunction(
        issues=[
            IssueDefinition(
                name=name,
                type=IssueType.DERIVED,
                domain=domain,
                value_map=ValueMap(entries={k: v for k, v in points.items()}),
                reservation_value_pence=0,
            )
        ]
    )


def test_pareto_frontier_two_party_linear():
    # 3 settlements on one issue. Utilities directly read from value_map.
    # A's value map prefers "x" (10), B's prefers "z" (10). "y" is a 5/5 compromise.
    u_a = _utility_from_scalar("issue", {"x": 10, "y": 5, "z": 0})
    u_b = _utility_from_scalar("issue", {"x": 0, "y": 5, "z": 10})
    settlements = [{"issue": "x"}, {"issue": "y"}, {"issue": "z"}]
    frontier = pareto_frontier(settlements, u_a, u_b)
    # All three are on the frontier (no one dominates another).
    assert len(frontier) == 3


def test_pareto_frontier_drops_dominated():
    # Four settlements: "best", "dom", "also_best", "also_dom".
    # "dom" is strictly worse than "best" for both parties.
    u_a = _utility_from_scalar("k", {"best": 10, "dom": 3, "also_best": 5, "also_dom": 2})
    u_b = _utility_from_scalar("k", {"best": 5, "dom": 2, "also_best": 10, "also_dom": 4})
    settlements = [{"k": x} for x in ["best", "dom", "also_best", "also_dom"]]
    frontier = pareto_frontier(settlements, u_a, u_b)
    keys = {s["k"] for s in frontier}
    assert keys == {"best", "also_best"}


def test_pareto_frontier_handles_ties():
    # Two settlements with identical utility for both parties. Both are on the frontier.
    u_a = _utility_from_scalar("k", {"x": 5, "y": 5})
    u_b = _utility_from_scalar("k", {"x": 5, "y": 5})
    frontier = pareto_frontier([{"k": "x"}, {"k": "y"}], u_a, u_b)
    assert len(frontier) == 2


from src.nash import NashResult, individually_rational, nash_bargain


def test_individually_rational_filters_below_batna():
    u_a = _utility_from_scalar("k", {"x": 10, "y": 4, "z": 1})
    u_b = _utility_from_scalar("k", {"x": 1, "y": 5, "z": 10})
    settlements = [{"k": "x"}, {"k": "y"}, {"k": "z"}]
    # A's BATNA = 3, B's BATNA = 3 → only "y" is IR for both.
    ir = individually_rational(settlements, u_a, u_b, batna_a=3, batna_b=3)
    assert ir == [{"k": "y"}]


def test_nash_bargain_selects_max_product():
    # Utilities: settlement "split" gives (10, 10); "greedy_a" gives (20, 2); "greedy_b" gives (2, 20).
    # Nash products: split = (10-0)*(10-0)=100; greedy_a = 20*2=40; greedy_b=40. Winner: split.
    u_a = _utility_from_scalar("k", {"split": 10, "greedy_a": 20, "greedy_b": 2})
    u_b = _utility_from_scalar("k", {"split": 10, "greedy_a": 2, "greedy_b": 20})
    settlements = [{"k": "split"}, {"k": "greedy_a"}, {"k": "greedy_b"}]
    result = nash_bargain(settlements, u_a, u_b, batna_a=0, batna_b=0)
    assert result is not None
    assert result.settlement == {"k": "split"}
    assert result.nash_product == 100


def test_nash_bargain_returns_none_when_ir_empty():
    u_a = _utility_from_scalar("k", {"x": 1, "y": 2})
    u_b = _utility_from_scalar("k", {"x": 1, "y": 2})
    settlements = [{"k": "x"}, {"k": "y"}]
    # Both BATNAs above max utility → IR set empty.
    result = nash_bargain(settlements, u_a, u_b, batna_a=100, batna_b=100)
    assert result is None


def test_nash_bargain_flags_low_gain():
    # A settlement whose utility gain over BATNA is less than 20% of
    # that party's preference range should set low_gain_flag True.
    u_a = _utility_from_scalar("k", {"win": 100, "lose": 0})
    u_b = _utility_from_scalar("k", {"win": 100, "lose": 0})
    settlements = [{"k": "win"}, {"k": "lose"}]
    # Both parties BATNA = 90; gain on "win" = 10; preference range = 100 -> 10% < 20% threshold.
    result = nash_bargain(settlements, u_a, u_b, batna_a=90, batna_b=90)
    assert result is not None
    assert result.low_gain_flag is True


from src.nash import coarsen_until_budget_fits


def test_coarsen_halves_domain_size_once_per_iteration():
    from src.models import IssueType, OutcomeValue
    from src.utility import IssueDefinition, ValueMap

    # Monetary-anchor issue with step 500, range 0..12000 -> 25 values.
    step = 500
    values = list(range(0, 12001, step))
    issue = IssueDefinition(
        name="payment_amount",
        type=IssueType.MONETARY_ANCHOR,
        domain=[OutcomeValue.from_raw(v) for v in values],
        value_map=ValueMap(entries={str(v): v * 100 for v in values}),
        reservation_value_pence=0,
    )
    binary = _binary_issue("extra", "y", "n")
    # Starting grid size: 25 * 2 = 50.  Set budget absurdly low so coarsening triggers twice.
    coarsened, events = coarsen_until_budget_fits([issue, binary], budget=20)
    anchor = next(i for i in coarsened if i.name == "payment_amount")
    # After doubling step twice: step=2000 -> values 0..12000 step 2000 = 7 values. 7*2=14 <= 20.
    assert len(anchor.domain) == 7
    assert len(events) == 2


def test_coarsen_noop_when_already_fits():
    issues = [_binary_issue("x", "y", "n"), _binary_issue("z", "y", "n")]
    coarsened, events = coarsen_until_budget_fits(issues, budget=500_000)
    assert events == []
    # Domain unchanged.
    assert len(coarsened[0].domain) == 2


def test_coarsen_raises_when_no_monetary_anchor_present():
    # All binary DERIVED issues, grid too large, no anchor to coarsen.
    many_binaries = [_binary_issue(f"b{i}", "y", "n") for i in range(25)]  # 2^25 > 500k
    with pytest.raises(GridTooLarge):
        coarsen_until_budget_fits(many_binaries, budget=500_000)


def test_coarsen_raises_when_anchor_domain_already_at_minimum():
    from src.models import IssueType, OutcomeValue
    from src.utility import IssueDefinition, ValueMap

    # Monetary anchor with only 2 values (cannot be coarsened further).
    anchor = IssueDefinition(
        name="payment",
        type=IssueType.MONETARY_ANCHOR,
        domain=[OutcomeValue.from_raw(0), OutcomeValue.from_raw(10000)],
        value_map=ValueMap(entries={"0": 0, "10000": 10000 * 100}),
        reservation_value_pence=0,
    )
    many_binaries = [_binary_issue(f"b{i}", "y", "n") for i in range(20)]  # 2*2^20 > 500k
    with pytest.raises(GridTooLarge):
        coarsen_until_budget_fits([anchor, *many_binaries], budget=500_000)


from src.nash import sensitivity_analysis


def test_sensitivity_stable_when_winner_has_wide_margin():
    # "win" dominates "lose" by a huge margin; ±10% won't flip it.
    u_a = _utility_from_scalar("k", {"win": 1000, "lose": 0})
    u_b = _utility_from_scalar("k", {"win": 1000, "lose": 0})
    settlements = [{"k": "win"}, {"k": "lose"}]
    result = nash_bargain(settlements, u_a, u_b, batna_a=0, batna_b=0)
    report = sensitivity_analysis(result, settlements, u_a, u_b, batna_a=0, batna_b=0)
    assert report.stable is True
    assert report.flipped_under == []


def test_sensitivity_unstable_when_winner_narrow():
    # "a" barely edges "b"; ±10% perturbation can flip winner.
    u_a = _utility_from_scalar("k", {"a": 100, "b": 99})
    u_b = _utility_from_scalar("k", {"a": 99, "b": 100})
    settlements = [{"k": "a"}, {"k": "b"}]
    result = nash_bargain(settlements, u_a, u_b, batna_a=0, batna_b=0)
    report = sensitivity_analysis(result, settlements, u_a, u_b, batna_a=0, batna_b=0)
    assert report.stable is False
