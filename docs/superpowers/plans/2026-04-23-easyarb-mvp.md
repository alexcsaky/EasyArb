# EasyArb MVP Implementation Plan

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the MVP of an AI-mediated dispute-resolution system that runs the SME-to-SME payment scenario end-to-end, demonstrating the two-delegate + neutral-mediator architecture with a code-level and LLM-level firewall, Nash bargaining over a £-denominated utility space, and Phase 2 issue expansion producing value-creating settlements.

**Architecture:** Hybrid LLM + classical Python. Classical code owns correctness-critical work (Pareto filter, Nash bargaining, firewall enforcement, session state, log redaction). LLM calls handle preference elicitation, principal personas, issue expansion, and rationale generation. Five role-scoped Anthropic clients (two delegates, one mediator, two personas) for audit clarity. Session persistence splits per-role into `sessions/{id}/{session,delegate_a,delegate_b,mediator}.json` plus a privacy-tagged `log.jsonl` that is redacted into `audit.log.jsonl` at session-end.

**Tech Stack:** Python ≥3.11, `anthropic` SDK, `pydantic` v2 for structured LLM I/O and privacy-tagged log schemas, `pytest` for testing, `Decimal` / integer pence for monetary arithmetic (never float).

**Sources:**
- Primary spec: `SPEC.md` v1.0 (23 April 2026).
- Design addendum: `docs/superpowers/specs/2026-04-23-easyarb-design.md` — authoritative where it conflicts with SPEC.md.
- Build order driven by addendum §9.8.

**Reference skills used during execution:**
- @superpowers:test-driven-development — every task is failing-test-first.
- @superpowers:systematic-debugging — if any task stalls.
- @superpowers:verification-before-completion — before marking a chunk complete.

---

## File Structure Map

```
EasyArb/
├── pyproject.toml                          # project metadata + dependencies
├── .env.example                            # ANTHROPIC_API_KEY placeholder
├── README.md                               # setup + demo instructions
├── main.py                                 # demo entrypoint
├── SPEC.md                                 # (existing) primary spec
│
├── docs/superpowers/
│   ├── specs/2026-04-23-easyarb-design.md  # (existing) addendum
│   └── plans/2026-04-23-easyarb-mvp.md     # this plan
│
├── src/
│   ├── __init__.py
│   ├── models.py                           # shared Pydantic models (Settlement, Issue, etc.)
│   ├── utility.py                          # UtilityFunction, ValueMap, contribution (D2, D3)
│   ├── nash.py                             # grid enumeration, Pareto filter, Nash product
│   ├── batna.py                            # BATNA elicitation + computation (§4)
│   ├── personas.py                         # PersonaDefinition Pydantic schema (D1)
│   ├── principal.py                        # PersonaBackend + ScriptedBackend + QuestionIntent (D1)
│   ├── clients.py                          # role-scoped Anthropic clients (D4 L2)
│   ├── firewall.py                         # code-level access enforcement
│   ├── delegate.py                         # elicitation + validation + mediator interface
│   ├── mediator.py                         # optimisation + rationale + issue expansion
│   ├── issue_expansion.py                  # Phase 2 candidates + budget + coarsening (D6)
│   ├── redaction.py                        # hard filter + log redaction (D4 L3, D8)
│   ├── logger.py                           # privacy-tagged structured logging (D8)
│   ├── settlement.py                       # settlement markdown document (§10)
│   └── session.py                          # per-role file layout, phase state (D5, D7)
│
├── prompts/
│   ├── delegate_elicit.md
│   ├── delegate_validate.md
│   ├── delegate_batna.md
│   ├── mediator_expand.md
│   ├── mediator_rationale.md
│   └── persona_respond.md
│
├── scenarios/
│   ├── __init__.py
│   └── sme_payment.py                      # PersonaDefinition + ScriptedReplies for SME
│
└── tests/
    ├── __init__.py
    ├── conftest.py                         # shared pytest fixtures
    ├── test_utility.py                     # D2/D3 schema + contribution computation
    ├── test_nash.py                        # Nash + Pareto on known cases
    ├── test_firewall.py                    # multi-layer firewall (D4)
    ├── test_redaction.py                   # hard filter + log redaction
    ├── test_session.py                     # per-role files + resume
    ├── test_scenario.py                    # E2E SME scenario with ScriptedBackend
    └── test_sensitivity.py                 # sensitivity analysis (§7.4)
```

Runtime directories `sessions/` and `logs/` are gitignored and created on first run.

---

## Chunk 1: Foundation — scaffolding + deterministic classical core

Goal: a fully-tested classical core. After this chunk, `pytest` passes, Nash bargaining math is verified on hand-computed cases, the utility/£-contribution model is locked down, and the grid enumerator + auto-coarsening logic is ready to plug into a mediator later.

No LLM calls, no network, no firewall, no session state. Classical Python only.

**Scope note:** Addendum §9.8 step 1 pairs `utility.py` with `scenarios/sme_payment.py`. This chunk creates `scenarios/__init__.py` only and defers `sme_payment.py` to Chunk 3, because the scenario needs `PersonaDefinition` (D1) which lives in Chunk 2. This is an intentional chunking decision — do not implement `scenarios/sme_payment.py` here.

**General convention:** every `append to src/X.py` step in this chunk means add the new code below existing functions, **except imports** — new imports belong in the top-of-file imports block alongside existing ones. Do not leave imports scattered mid-module.

### Task 1: Project scaffolding

**Files:**
- Create: `pyproject.toml`
- Create: `.env.example`
- Create: `README.md`
- Create: `src/__init__.py`
- Create: `tests/__init__.py`
- Create: `tests/conftest.py`
- Create: `scenarios/__init__.py`

- [ ] **Step 1: Write `pyproject.toml`**

```toml
[project]
name = "easyarb"
version = "0.1.0"
description = "AI-mediated dispute resolution MVP"
requires-python = ">=3.11"
dependencies = [
    "anthropic>=0.40.0",
    "pydantic>=2.8.0",
    "python-dotenv>=1.0.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0.0",
    "pytest-mock>=3.12.0",
]

[tool.pytest.ini_options]
testpaths = ["tests"]
python_files = ["test_*.py"]
pythonpath = ["."]
addopts = "-q"

[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[tool.setuptools.packages.find]
include = ["src*", "scenarios*"]
```

- [ ] **Step 2: Write `.env.example`**

```
# Copy this file to .env and fill in the key
ANTHROPIC_API_KEY=sk-ant-...
```

- [ ] **Step 3: Write `README.md`**

```markdown
# EasyArb

AI-mediated dispute resolution MVP. See `SPEC.md` and `docs/superpowers/specs/2026-04-23-easyarb-design.md` for architecture.

## Setup

```bash
python -m venv .venv
source .venv/Scripts/activate     # Git Bash / MINGW
# or: .venv\Scripts\activate      # Windows cmd / PowerShell
pip install -e ".[dev]"
cp .env.example .env               # then edit .env to add your key
```

## Run tests

```bash
pytest
```

## Run demo

```bash
python main.py --scenario sme_payment --mode scripted
```

`--mode persona` runs the full LLM persona elicitation (costs tokens, variable output).
```

- [ ] **Step 4: Write `src/__init__.py`, `tests/__init__.py`, `scenarios/__init__.py` as empty files**

Each is a single blank file.

- [ ] **Step 5: Write `tests/conftest.py`**

```python
"""Shared pytest fixtures for EasyArb tests."""
from __future__ import annotations

from decimal import Decimal

import pytest


@pytest.fixture
def pence():
    """Convenience: turn £X into integer pence."""
    def _convert(pounds: float | int | str | Decimal) -> int:
        return int(Decimal(str(pounds)) * 100)
    return _convert
```

- [ ] **Step 6: Install and verify environment**

Run:
```bash
python -m venv .venv && .venv/Scripts/pip install -e ".[dev]"
.venv/Scripts/pytest --collect-only
```
Expected: `no tests ran in ...` or equivalent empty-collection output, no import errors.

- [ ] **Step 7: Commit**

```bash
git add pyproject.toml .env.example README.md src/__init__.py tests/__init__.py tests/conftest.py scenarios/__init__.py
git commit -m "chore: project scaffolding and pytest environment"
```

---

### Task 2: Shared models (`src/models.py`)

**Files:**
- Create: `src/models.py`
- Test: `tests/test_models.py`

Responsibility: Pydantic base classes and shared enumerations used across utility, nash, and session modules. Keeps type imports shallow.

- [ ] **Step 1: Write the failing test**

Create `tests/test_models.py`:

```python
import pytest
from pydantic import ValidationError

from src.models import IssueType, OutcomeValue, Party


def test_party_enum_has_a_and_b():
    assert Party.A.value == "A"
    assert Party.B.value == "B"


def test_issue_type_enum_values():
    assert IssueType.MONETARY_ANCHOR.value == "monetary_anchor"
    assert IssueType.DERIVED.value == "derived"


def test_outcome_value_wraps_string_or_int():
    v1 = OutcomeValue.from_raw("yes")
    assert v1.as_key() == "yes"
    v2 = OutcomeValue.from_raw(12000)
    assert v2.as_key() == "12000"


def test_outcome_value_rejects_floats():
    with pytest.raises(ValidationError):
        OutcomeValue.from_raw(12000.5)
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `pytest tests/test_models.py -v`
Expected: FAIL with `ImportError: cannot import name 'IssueType' from 'src.models'`.

- [ ] **Step 3: Write minimal implementation**

Create `src/models.py`:

```python
"""Shared Pydantic models for EasyArb.

Keep this module free of dependencies on other src modules so it can be
imported from anywhere without circular-import risk.
"""
from __future__ import annotations

from decimal import Decimal
from enum import Enum
from typing import Union

from pydantic import BaseModel, ConfigDict, field_validator


class Party(str, Enum):
    A = "A"
    B = "B"


class IssueType(str, Enum):
    MONETARY_ANCHOR = "monetary_anchor"
    DERIVED = "derived"


class OutcomeValue(BaseModel):
    """An outcome on an issue's discrete domain.

    Stored as a string or int; floats are rejected to prevent silent
    rounding in monetary contexts (see addendum §10.1).
    """
    model_config = ConfigDict(frozen=True)
    raw: Union[str, int]

    @field_validator("raw")
    @classmethod
    def _reject_floats(cls, v):
        if isinstance(v, bool):  # bools are ints in Python
            raise ValueError("OutcomeValue must be str or int, got bool")
        if isinstance(v, float):
            raise ValueError("OutcomeValue must be str or int, not float")
        return v

    @classmethod
    def from_raw(cls, raw: Union[str, int]) -> "OutcomeValue":
        return cls(raw=raw)

    def as_key(self) -> str:
        return str(self.raw)
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `pytest tests/test_models.py -v`
Expected: 4 passed.

- [ ] **Step 5: Commit**

```bash
git add src/models.py tests/test_models.py
git commit -m "feat(models): shared Party, IssueType, OutcomeValue enums"
```

---

### Task 3: Utility representation (`src/utility.py`) — minimal schema

**Files:**
- Create: `src/utility.py`
- Test: `tests/test_utility.py`

Responsibility: Pydantic models representing `UtilityFunction`, `IssueDefinition`, `ValueMap`. All monetary values stored as integer **pence**. Implements addendum §9.1's revised schema (no canonical `weight` field; `value_map` entries are £-contributions expressed in pence).

Neutrality convention: contribution 0 = principal's baseline. Best > 0; worst may be ≤ 0.

- [ ] **Step 1: Write the failing test — schema structure**

Create `tests/test_utility.py`:

```python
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
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `pytest tests/test_utility.py -v`
Expected: FAIL with `ImportError: cannot import name 'UtilityFunction' from 'src.utility'`.

- [ ] **Step 3: Write minimal implementation**

Create `src/utility.py`:

```python
"""Utility function representation.

All monetary values are stored as **integer pence** (never float).
Per addendum D2, utility is £-denominated; the value_map entries are
£-contributions stored in pence. The `weight` field from SPEC §5.2 is
intentionally absent — it is a derived display quantity, not an input.

Neutrality convention (addendum D3): contribution 0 = baseline.
"""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, field_validator

from src.models import IssueType, OutcomeValue


class ValueMap(BaseModel):
    """Mapping from outcome-as-string-key to £-contribution in pence."""
    model_config = ConfigDict(frozen=True)
    entries: dict[str, int]

    @field_validator("entries")
    @classmethod
    def _reject_float_values(cls, v: dict):
        for key, val in v.items():
            if isinstance(val, bool) or not isinstance(val, int):
                raise ValueError(
                    f"ValueMap.entries['{key}'] must be int pence, got {type(val).__name__}"
                )
        return v

    def contribution_for(self, outcome_key: str) -> int:
        if outcome_key not in self.entries:
            raise KeyError(f"Outcome '{outcome_key}' not in value_map")
        return self.entries[outcome_key]


class IssueDefinition(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    type: IssueType
    domain: list[OutcomeValue]
    value_map: ValueMap
    reservation_value_pence: int


class UtilityFunction(BaseModel):
    model_config = ConfigDict(frozen=True)

    issues: list[IssueDefinition]

    def total_contribution(self, settlement: dict[str, str]) -> int:
        """Total £-contribution (in pence) for a settlement.

        `settlement` maps issue_name -> outcome_key (str).
        """
        total = 0
        for issue in self.issues:
            key = settlement[issue.name]
            total += issue.value_map.contribution_for(key)
        return total

    def issue_by_name(self, name: str) -> IssueDefinition:
        for issue in self.issues:
            if issue.name == name:
                return issue
        raise KeyError(f"No issue named '{name}' in utility function")
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `pytest tests/test_utility.py -v`
Expected: 4 passed.

- [ ] **Step 5: Commit**

```bash
git add src/utility.py tests/test_utility.py
git commit -m "feat(utility): £-denominated UtilityFunction + ValueMap with pence integer storage"
```

---

### Task 4: Grid enumeration (`src/nash.py` part 1)

**Files:**
- Create: `src/nash.py`
- Test: `tests/test_nash.py`

Responsibility: Cartesian-product enumeration of the settlement grid from a list of `IssueDefinition`. Pure function; O(product of domain sizes). Raises `GridTooLarge` if the product exceeds the budget (500,000 per addendum §6).

- [ ] **Step 1: Write the failing test**

Create `tests/test_nash.py`:

```python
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
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `pytest tests/test_nash.py -v`
Expected: FAIL with `ImportError`.

- [ ] **Step 3: Write minimal implementation**

Create `src/nash.py`:

```python
"""Nash bargaining: grid enumeration, Pareto filter, Nash product selection.

Addendum §6 (D6) specifies:
- Grid budget: 500,000 settlements.
- Pareto filter uses two-party sort + scan (O(N log N)).
"""
from __future__ import annotations

from itertools import product
from typing import Iterable, Iterator

from src.utility import IssueDefinition


DEFAULT_GRID_BUDGET = 500_000


class GridTooLarge(Exception):
    """Raised when the enumerated grid exceeds the configured budget."""


def enumerate_grid(
    issues: list[IssueDefinition],
    budget: int = DEFAULT_GRID_BUDGET,
) -> Iterator[dict[str, str]]:
    """Yield every settlement (as dict of issue_name -> outcome_key) in the grid.

    Checks projected size against `budget` before enumeration; raises
    GridTooLarge if exceeded.
    """
    size = 1
    for issue in issues:
        size *= len(issue.domain)
    if size > budget:
        raise GridTooLarge(
            f"Grid size {size} exceeds budget {budget}; "
            f"{len(issues)} issues, domains {[len(i.domain) for i in issues]}"
        )
    domains = [[v.as_key() for v in issue.domain] for issue in issues]
    names = [issue.name for issue in issues]
    for combo in product(*domains):
        yield dict(zip(names, combo, strict=True))
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `pytest tests/test_nash.py -v`
Expected: 3 passed.

- [ ] **Step 5: Commit**

```bash
git add src/nash.py tests/test_nash.py
git commit -m "feat(nash): grid enumeration with 500k settlement budget and GridTooLarge guard"
```

---

### Task 5: Pareto filter (sort-scan, O(N log N))

**Files:**
- Modify: `src/nash.py`
- Modify: `tests/test_nash.py`

Responsibility: given a list of settlements and two utility functions, return the Pareto frontier using the two-dimensional sort-scan algorithm (sort by `u_A` descending, scan tracking running max of `u_B`; drop dominated). Ties on `u_A` broken by `u_B` descending so the running-max update is correct.

- [ ] **Step 1: Write the failing test**

Append to `tests/test_nash.py`:

```python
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
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `pytest tests/test_nash.py -v`
Expected: 3 new tests FAIL with `ImportError: cannot import name 'pareto_frontier'`.

- [ ] **Step 3: Write minimal implementation**

Append to `src/nash.py`:

```python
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
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `pytest tests/test_nash.py -v`
Expected: all tests pass (6 total now).

- [ ] **Step 5: Commit**

```bash
git add src/nash.py tests/test_nash.py
git commit -m "feat(nash): Pareto frontier via sort-scan on two-party utility"
```

---

### Task 6: IR filtering and Nash product selection

**Files:**
- Modify: `src/nash.py`
- Modify: `tests/test_nash.py`

Responsibility: given a settlement list, two utility functions, and two BATNA values (in pence), return:
1. The Individually Rational set (filter of settlements where both parties' utility ≥ their BATNA).
2. The Pareto-efficient IR subset.
3. The Nash bargaining optimum (the Pareto-IR settlement maximising `(u_A − BATNA_A) × (u_B − BATNA_B)`).

Returns `None` if the IR set is empty.

- [ ] **Step 1: Write the failing test**

Append to `tests/test_nash.py`:

```python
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
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `pytest tests/test_nash.py -v`
Expected: new tests FAIL with `ImportError: cannot import name 'NashResult'`.

- [ ] **Step 3: Write minimal implementation**

Append to `src/nash.py`:

```python
from dataclasses import dataclass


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
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `pytest tests/test_nash.py -v`
Expected: 10 passed.

- [ ] **Step 5: Commit**

```bash
git add src/nash.py tests/test_nash.py
git commit -m "feat(nash): IR filter + Nash product selection with low-gain flag"
```

---

### Task 7: Auto-coarsening helper

**Files:**
- Modify: `src/nash.py`
- Modify: `tests/test_nash.py`

Responsibility: given a list of issues and a budget, if the grid is too large, return a modified issue list with the monetary-anchor issue's domain coarsened by doubling its step size. Idempotent and iterative until either the grid fits or the anchor domain has ≤ 2 entries.

- [ ] **Step 1: Write the failing test**

Append to `tests/test_nash.py`:

```python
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
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `pytest tests/test_nash.py -v`
Expected: new tests FAIL with `ImportError`.

- [ ] **Step 3: Write minimal implementation**

Append to `src/nash.py`:

```python
from src.models import IssueType, OutcomeValue
from src.utility import IssueDefinition, ValueMap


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
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `pytest tests/test_nash.py -v`
Expected: 14 passed (10 prior + 4 new).

- [ ] **Step 5: Commit**

```bash
git add src/nash.py tests/test_nash.py
git commit -m "feat(nash): auto-coarsen monetary-anchor domain until grid fits budget"
```

---

### Task 8: Sensitivity analysis scaffolding

**Files:**
- Modify: `src/nash.py`
- Modify: `tests/test_nash.py`

Responsibility: Given a Nash result and the utility inputs, perturb each party's per-issue `value_map` contributions by ±10%, re-run Nash selection on each perturbation, and return whether the selected settlement changed (sensitivity flag per SPEC §7.4).

- [ ] **Step 1: Write the failing test**

Append to `tests/test_nash.py`:

```python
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
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `pytest tests/test_nash.py -v`
Expected: new tests FAIL with `ImportError`.

- [ ] **Step 3: Write minimal implementation**

Append to `src/nash.py`:

```python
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
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `pytest tests/test_nash.py -v`
Expected: 16 passed total (14 prior + 2 new).

- [ ] **Step 5: Commit**

```bash
git add src/nash.py tests/test_nash.py
git commit -m "feat(nash): sensitivity analysis via ±10% weight perturbation"
```

---

### Task 9: End-of-chunk verification

- [ ] **Step 1: Run full test suite**

Run: `pytest -v`
Expected: all tests passed (target: ~15+).

- [ ] **Step 2: Run coverage sanity check (optional)**

Run: `pytest --tb=short`
Expected: clean output, no warnings about deprecated Pydantic features.

- [ ] **Step 3: Confirm git log**

Run: `git log --oneline`
Expected: ~8 commits on `main` since the initial scaffolding.

- [ ] **Step 4: Chunk 1 done**

Before proceeding to Chunk 2, confirm:
- `src/models.py`, `src/utility.py`, `src/nash.py` implemented and tested.
- No LLM code yet.
- `pytest -q` exits 0.

---

## Chunk 2: Firewall + role-scoped clients + BATNA + LLM preference elicitation

Goal: build the structural skeleton that safely hosts LLM calls. After this chunk: a `Delegate` class holds private state behind code-level access barriers; five role-scoped Anthropic clients exist; BATNA can be elicited from a principal (via mockable LLM calls) and computed deterministically; preference elicitation drives the LLM to produce structured `UtilityFunction` outputs that are Pydantic-validated; scenario-pair validation iterates up to 3 rounds.

Covers addendum §9.8 build steps 3–6. No personas yet, no mediator, no sessions. `tests/test_firewall.py` passes on code-level isolation tests; `tests/test_batna.py` passes on computation; `tests/test_elicitation.py` passes with mocked LLM responses.

**Test philosophy for LLM-touching modules:** every LLM call goes through a thin adapter (`clients.py`). Tests inject a mock client so no network traffic is required to run CI. The mock returns pre-canned `Message` objects; we assert on the request shape (system prompt, user message, response_format) and the parsed output.

### Task 10: Firewall primitives (`src/firewall.py`)

**Files:**
- Create: `src/firewall.py`
- Test: `tests/test_firewall.py`

Responsibility: marker decorators/types that make private state structurally distinct, plus a pure helper `assert_no_cross_access(delegate_a, delegate_b)` used by tests to verify neither delegate's attributes reference the other's private state.

- [ ] **Step 1: Write the failing test**

Create `tests/test_firewall.py`:

```python
import pytest

from src.firewall import (
    FirewallViolation,
    PrivateState,
    assert_no_cross_access,
)


class _DummyDelegate:
    """Minimal stand-in for a Delegate with private state."""
    def __init__(self, party_name: str):
        self.party_name = party_name                        # public
        self._private = PrivateState(owner=party_name, payload={"utility": 12345})


def test_private_state_requires_owner():
    s = PrivateState(owner="A", payload={"x": 1})
    assert s.owner == "A"
    assert s.payload == {"x": 1}


def test_private_state_rejects_wrong_reader():
    s = PrivateState(owner="A", payload={"x": 1})
    assert s.readable_by("A") is True
    assert s.readable_by("B") is False
    with pytest.raises(FirewallViolation):
        s.read_as("B")


def test_assert_no_cross_access_passes_when_delegates_separate():
    a = _DummyDelegate("A")
    b = _DummyDelegate("B")
    assert_no_cross_access(a, b)  # must not raise


def test_assert_no_cross_access_raises_when_leak_present():
    a = _DummyDelegate("A")
    b = _DummyDelegate("B")
    # Simulate a leak: delegate A has a reference to B's private state.
    a._leaked_ref_to_b_private = b._private
    with pytest.raises(FirewallViolation):
        assert_no_cross_access(a, b)
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `pytest tests/test_firewall.py -v`
Expected: FAIL with `ImportError`.

- [ ] **Step 3: Write minimal implementation**

Create `src/firewall.py`:

```python
"""Code-level firewall primitives (addendum D4 Layer 1).

Provides:
- `PrivateState`: owner-tagged container for per-party private data.
- `FirewallViolation`: exception for cross-party access attempts.
- `assert_no_cross_access(a, b)`: test helper that walks object graphs
  and raises if `a` holds any reference to a PrivateState owned by `b`
  (or vice versa).

This module contains NO LLM code and makes no network calls.
"""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict


class FirewallViolation(Exception):
    """Raised when one party attempts to access another party's private state."""


class PrivateState(BaseModel):
    """Owner-tagged private state. The owner is a party identifier string ('A' or 'B')."""
    model_config = ConfigDict(arbitrary_types_allowed=True)

    owner: str
    payload: dict[str, Any]

    def readable_by(self, reader: str) -> bool:
        return reader == self.owner

    def read_as(self, reader: str) -> dict[str, Any]:
        if not self.readable_by(reader):
            raise FirewallViolation(
                f"Party '{reader}' attempted to read PrivateState owned by '{self.owner}'"
            )
        return self.payload


def _walk_object(obj: Any, seen: set[int]) -> list[PrivateState]:
    """Return every PrivateState reachable from `obj` via attribute/dict/list traversal."""
    if id(obj) in seen:
        return []
    seen.add(id(obj))
    found: list[PrivateState] = []
    if isinstance(obj, PrivateState):
        found.append(obj)
        return found
    if isinstance(obj, dict):
        for v in obj.values():
            found.extend(_walk_object(v, seen))
        return found
    if isinstance(obj, (list, tuple, set)):
        for item in obj:
            found.extend(_walk_object(item, seen))
        return found
    attrs = getattr(obj, "__dict__", None)
    if attrs:
        for v in attrs.values():
            found.extend(_walk_object(v, seen))
    return found


def assert_no_cross_access(delegate_a: Any, delegate_b: Any) -> None:
    """Raise FirewallViolation if either delegate holds a reference to the other's PrivateState."""
    a_states = _walk_object(delegate_a, set())
    b_states = _walk_object(delegate_b, set())

    for state in a_states:
        if state.owner not in ("A",):
            raise FirewallViolation(
                f"Delegate A reaches PrivateState owned by '{state.owner}'"
            )
    for state in b_states:
        if state.owner not in ("B",):
            raise FirewallViolation(
                f"Delegate B reaches PrivateState owned by '{state.owner}'"
            )
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `pytest tests/test_firewall.py -v`
Expected: 4 passed.

- [ ] **Step 5: Commit**

```bash
git add src/firewall.py tests/test_firewall.py
git commit -m "feat(firewall): PrivateState + assert_no_cross_access (D4 Layer 1)"
```

---

### Task 11: Role-scoped Anthropic clients (`src/clients.py`)

**Files:**
- Create: `src/clients.py`
- Test: `tests/test_clients.py`

Responsibility: addendum D4 Layer 2 — expose exactly five `Anthropic()` client instances by role. Each has its own system prompt base and its own log destination tag. Single API key backs all clients. A `get_client_for_role(role)` function returns the right one.

**Test philosophy:** we don't test the real SDK here; we test that our module exposes the five distinct roles and that `get_client_for_role` returns a client tagged with the requested role. For mocking in later tasks we use a `FakeAnthropic` stand-in with the same interface.

- [ ] **Step 1: Write the failing test**

Create `tests/test_clients.py`:

```python
import pytest

from src.clients import Role, RoleClient, get_client_for_role


def test_role_enum_has_five_members():
    expected = {"delegate_a", "delegate_b", "mediator", "persona_a", "persona_b"}
    assert {r.value for r in Role} == expected


def test_get_client_for_role_returns_tagged_instance(monkeypatch):
    # Ensure env var is set so clients initialise.
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test")

    client_a = get_client_for_role(Role.DELEGATE_A)
    client_b = get_client_for_role(Role.DELEGATE_B)
    assert isinstance(client_a, RoleClient)
    assert client_a.role is Role.DELEGATE_A
    assert client_b.role is Role.DELEGATE_B
    assert client_a is not client_b


def test_role_client_has_system_prompt_base(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test")
    client = get_client_for_role(Role.MEDIATOR)
    assert client.system_prompt_base
    assert "mediator" in client.system_prompt_base.lower()


def test_role_client_missing_api_key_raises(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    # Force re-initialisation by asking for a role the module hasn't constructed yet.
    from src.clients import _RoleClients, Role as R
    with pytest.raises(RuntimeError, match="ANTHROPIC_API_KEY"):
        _RoleClients.build(R.PERSONA_A)
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `pytest tests/test_clients.py -v`
Expected: FAIL with `ImportError`.

- [ ] **Step 3: Write minimal implementation**

Create `src/clients.py`:

```python
"""Role-scoped Anthropic client instances (addendum D4 Layer 2).

Five role clients: delegate_a, delegate_b, mediator, persona_a, persona_b.
Each has its own `system_prompt_base` string. All share one API key.

Keeping them distinct instances is an audit affordance, not a security
boundary (the Anthropic API is stateless per call).
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from enum import Enum
from typing import Any

from anthropic import Anthropic


class Role(str, Enum):
    DELEGATE_A = "delegate_a"
    DELEGATE_B = "delegate_b"
    MEDIATOR = "mediator"
    PERSONA_A = "persona_a"
    PERSONA_B = "persona_b"


_SYSTEM_PROMPT_BASE = {
    Role.DELEGATE_A: "You are Delegate A, a neutral agent representing Party A in a dispute. Follow your elicitation protocol exactly. Never reveal Party B's information (you do not have access to it).",
    Role.DELEGATE_B: "You are Delegate B, a neutral agent representing Party B in a dispute. Follow your elicitation protocol exactly. Never reveal Party A's information (you do not have access to it).",
    Role.MEDIATOR: "You are the Mediator, a neutral component in a dispute-resolution system. Your job is to help both parties find a settlement that both prefer to their alternatives. Never disclose private values of either party; generate rationale only at the joint-principle level.",
    Role.PERSONA_A: "You are Party A in a commercial dispute. Respond as the principal described in your persona prompt. Never reveal information not in your persona.",
    Role.PERSONA_B: "You are Party B in a commercial dispute. Respond as the principal described in your persona prompt. Never reveal information not in your persona.",
}


@dataclass
class RoleClient:
    role: Role
    anthropic: Any  # anthropic.Anthropic or a mock
    system_prompt_base: str


class _RoleClients:
    _cache: dict[Role, RoleClient] = {}

    @classmethod
    def build(cls, role: Role) -> RoleClient:
        if role in cls._cache:
            return cls._cache[role]
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            raise RuntimeError(
                "ANTHROPIC_API_KEY environment variable is not set; cannot build RoleClient"
            )
        client = RoleClient(
            role=role,
            anthropic=Anthropic(api_key=api_key),
            system_prompt_base=_SYSTEM_PROMPT_BASE[role],
        )
        cls._cache[role] = client
        return client

    @classmethod
    def reset_cache(cls) -> None:
        """Test helper: clear cached clients to force rebuild."""
        cls._cache.clear()


def get_client_for_role(role: Role) -> RoleClient:
    return _RoleClients.build(role)
```

- [ ] **Step 4: Add a conftest fixture to reset client cache between tests**

Append to `tests/conftest.py`:

```python
@pytest.fixture(autouse=True)
def _reset_role_clients():
    """Clear the module-level RoleClient cache between tests to avoid env-var bleed."""
    try:
        from src.clients import _RoleClients
        _RoleClients.reset_cache()
    except ImportError:
        pass
    yield
```

- [ ] **Step 5: Run the test to verify it passes**

Run: `pytest tests/test_clients.py -v`
Expected: 4 passed.

- [ ] **Step 6: Commit**

```bash
git add src/clients.py tests/test_clients.py tests/conftest.py
git commit -m "feat(clients): role-scoped Anthropic clients for delegates, mediator, personas (D4 L2)"
```

---

### Task 12: BATNA inputs schema and computation (`src/batna.py` part 1)

**Files:**
- Create: `src/batna.py`
- Test: `tests/test_batna.py`

Responsibility: SPEC.md §4 — Pydantic model for BATNA inputs (monetary fields in pence, probabilities in [0, 1]) and a pure function computing expected net recovery.

- [ ] **Step 1: Write the failing test**

Create `tests/test_batna.py`:

```python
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
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `pytest tests/test_batna.py -v`
Expected: FAIL with `ImportError`.

- [ ] **Step 3: Write minimal implementation**

Create `src/batna.py`:

```python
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
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `pytest tests/test_batna.py -v`
Expected: 4 passed.

- [ ] **Step 5: Commit**

```bash
git add src/batna.py tests/test_batna.py
git commit -m "feat(batna): BatnaInputs Pydantic schema and pure compute_batna function"
```

---

### Task 13: PersonaDefinition schema (`src/personas.py`)

**Files:**
- Create: `src/personas.py`
- Test: `tests/test_personas.py`

Responsibility: addendum D1 — Pydantic models that a scenario file uses to define principal personas. Used by `PersonaBackend` (Chunk 3) and `ScriptedBackend` (Chunk 3). Including here because `delegate.py` in this chunk needs the types to type-check against.

- [ ] **Step 1: Write the failing test**

Create `tests/test_personas.py`:

```python
import pytest
from pydantic import ValidationError

from src.personas import (
    BATNADrivers,
    LatentInterest,
    PersonaDefinition,
    StatedInterest,
)


def test_persona_definition_minimal_construction(pence):
    p = PersonaDefinition(
        party_name="Alpha Consulting",
        company_name="Alpha Consulting Ltd",
        background="We completed a project for Party B; they paid £6000 of £18000 invoiced.",
        stated_interests=[
            StatedInterest(
                issue_name="payment_amount",
                preferred_outcome="12000",
                worth_in_pence=pence(12000),
            )
        ],
        latent_interests=[
            LatentInterest(
                issue_name="continued_retainer",
                description="Would value resuming the monthly retainer.",
                worth_in_pence=pence(3000),
                reveal_if_probed=True,
            )
        ],
        batna_drivers=BATNADrivers(
            escalation_option="small_claims",
            cost_estimate_pence=pence(2000),
            duration_months=6,
            p_success=0.7,
            p_collection=0.9,
        ),
        communication_style="Direct and numeric; mentions cash flow often.",
    )
    assert p.party_name == "Alpha Consulting"
    assert len(p.latent_interests) == 1


def test_persona_rejects_empty_background():
    with pytest.raises(ValidationError):
        PersonaDefinition(
            party_name="X",
            company_name=None,
            background="",
            stated_interests=[],
            latent_interests=[],
            batna_drivers=BATNADrivers(
                escalation_option="none",
                cost_estimate_pence=0,
                duration_months=0,
                p_success=0.0,
                p_collection=0.0,
            ),
            communication_style="curt",
        )
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `pytest tests/test_personas.py -v`
Expected: FAIL with `ImportError`.

- [ ] **Step 3: Write minimal implementation**

Create `src/personas.py`:

```python
"""Persona definitions for LLM-driven principal backends (addendum D1).

A `PersonaDefinition` is consumed by:
- `PersonaBackend` (in principal.py, Chunk 3): LLM call that acts as the
  principal, using the persona prompt as its ground truth.
- `ScriptedBackend` (in principal.py, Chunk 3): deterministic replay that
  ignores the persona and uses a separate `ScriptedReplies` dict. But the
  scenario module still declares the persona alongside the replies.

Monetary fields are in pence (integer).
"""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class StatedInterest(BaseModel):
    model_config = ConfigDict(frozen=True)

    issue_name: str
    preferred_outcome: str
    worth_in_pence: int = Field(ge=0)


class LatentInterest(BaseModel):
    model_config = ConfigDict(frozen=True)

    issue_name: str
    description: str
    worth_in_pence: int = Field(ge=0)
    reveal_if_probed: bool = True


class BATNADrivers(BaseModel):
    model_config = ConfigDict(frozen=True)

    escalation_option: str             # e.g. "small_claims", "arbitration", "none"
    cost_estimate_pence: int = Field(ge=0)
    duration_months: int = Field(ge=0)
    p_success: float = Field(ge=0.0, le=1.0)
    p_collection: float = Field(ge=0.0, le=1.0)


class PersonaDefinition(BaseModel):
    model_config = ConfigDict(frozen=True)

    party_name: str = Field(min_length=1)
    company_name: str | None = None
    background: str = Field(min_length=10)   # at least a sentence
    stated_interests: list[StatedInterest]
    latent_interests: list[LatentInterest]
    batna_drivers: BATNADrivers
    communication_style: str = Field(min_length=1)
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `pytest tests/test_personas.py -v`
Expected: 2 passed.

- [ ] **Step 5: Commit**

```bash
git add src/personas.py tests/test_personas.py
git commit -m "feat(personas): PersonaDefinition schema for LLM backends and scenarios (D1)"
```

---

### Task 14: Delegate-side elicitation prompts (`prompts/`)

**Files:**
- Create: `prompts/delegate_elicit.md`
- Create: `prompts/delegate_validate.md`
- Create: `prompts/delegate_batna.md`

Responsibility: prompt templates used by the delegate for WTP/WTA elicitation, pairwise scenario validation, and BATNA elicitation. Templates use `{{placeholder}}` syntax; the delegate fills them at runtime.

No tests for this task — prompts are inputs to LLM calls tested indirectly in Tasks 15–17.

- [ ] **Step 1: Create `prompts/delegate_elicit.md`**

```markdown
# Delegate Preference Elicitation Prompt

You are conducting a structured preference interview with one party to a
commercial dispute. The issues in play are listed below. For each issue:

1. Ask the principal their best outcome and worst outcome on the discrete
   domain provided.
2. Ask how many £ they would pay to move from the worst outcome to the
   best outcome (Willingness-To-Pay), or how many £ they would accept to
   give up moving from the worst to the best (Willingness-To-Accept) —
   use whichever framing fits the direction of the issue.
3. Ask what outcome value on this issue would be unacceptable (below
   which they would reject any settlement on this issue alone). This is
   the reservation value for the issue.

After all issues are asked, confirm the totals with the principal and
return the structured output matching the schema below.

## Issues
{{issues_json}}

## Principal conversation so far
{{conversation_so_far}}

## Output format (JSON)
You MUST produce exactly this JSON:

{
  "issues": [
    {
      "name": "<issue_name>",
      "type": "monetary_anchor" | "derived",
      "domain": ["<outcome1>", "<outcome2>", ...],
      "value_map": {"<outcome>": <integer_pence>, ...},
      "reservation_value_pence": <integer_pence>
    }
  ]
}

Monetary values MUST be integers in pence (not pounds, not floats).
For the monetary-anchor issue (payment amount), `value_map` entries are the
outcome amounts themselves in pence (the contribution is the amount).
For derived issues, `value_map` entries are £-contributions relative to
neutral = 0, with best outcome positive and worst outcome <= 0 (negative if
the worst outcome is actively harmful; zero if it's just an absence).
```

- [ ] **Step 2: Create `prompts/delegate_validate.md`**

```markdown
# Delegate Scenario Validation Prompt

You have elicited a utility function from the principal. Below are 3–5
pairwise settlement scenarios generated from that function. For each
pair, state which the principal prefers, based on the elicited utility.

If the principal disagrees with a pairwise preference, identify whether
the disagreement is due to:
- A weight mismatch (the issue's importance is wrong)
- A value_map mismatch (specific outcomes' £-contributions are off)
- Misreporting (the principal wants to revise what they said)

## Elicited utility
{{utility_json}}

## Pairwise scenarios
{{scenario_pairs}}

## Principal conversation so far
{{conversation_so_far}}

## Output format (JSON)
{
  "validated": <bool>,
  "disagreements": [
    {
      "scenario_index": <int>,
      "principal_preferred": "A" | "B",
      "utility_implied": "A" | "B",
      "reason": "weight" | "value_map" | "misreport",
      "proposed_update": { ... }
    }
  ]
}

If `validated` is true, `disagreements` is empty. Otherwise, each
disagreement includes a proposed partial update to the utility function.
```

- [ ] **Step 3: Create `prompts/delegate_batna.md`**

```markdown
# Delegate BATNA Elicitation Prompt

You are helping the principal estimate the value of their Best
Alternative To a Negotiated Agreement. Conduct a semi-structured
interview per SPEC §4.2. For each escalation option the principal
identifies, elicit:

- Approximate financial cost in £
- Approximate duration in months
- Estimated probability of success (winning the case)
- Estimated probability of collecting in full if successful
- Any non-financial costs (monetised into £ — see below)

For non-financial costs, ask the principal to pick a rough monthly
monetary equivalent for stress, time, and relationship damage; multiply
by duration_months to get the monetised cost.

If the principal says "I don't know" to any parameter, offer a
typical-low / typical-median / typical-high range for their dispute
type and ask them to pick one.

## Dispute context
{{dispute_context}}

## Principal conversation so far
{{conversation_so_far}}

## Output format (JSON)
{
  "disputed_amount_pence": <int>,
  "p_success": <float 0..1>,
  "p_collection": <float 0..1>,
  "escalation_costs_pence": <int>,
  "monetised_time_costs_pence": <int>,
  "monetised_non_financial_costs_pence": <int>,
  "reasoning": "<1-2 sentence plain-English reasoning>"
}
```

- [ ] **Step 4: Verify the prompt files exist**

Run: `ls prompts/`
Expected: `delegate_batna.md`, `delegate_elicit.md`, `delegate_validate.md`.

- [ ] **Step 5: Commit**

```bash
git add prompts/
git commit -m "feat(prompts): delegate elicitation, validation, and BATNA prompt templates"
```

---

### Task 15: Delegate skeleton (`src/delegate.py`)

**Files:**
- Create: `src/delegate.py`
- Test: `tests/test_delegate.py`

Responsibility: the `Delegate` class holding private state (principal party identifier, elicited utility, BATNA), exposing a narrow public interface: `submit_to_mediator()` returns a `DelegateSubmission` Pydantic object. No LLM calls yet — those are wired in Tasks 16 and 17.

- [ ] **Step 1: Write the failing test**

Create `tests/test_delegate.py`:

```python
import pytest

from src.delegate import Delegate, DelegateSubmission
from src.firewall import FirewallViolation, assert_no_cross_access
from src.models import Party


def test_delegate_starts_without_submission():
    d = Delegate(party=Party.A)
    assert d.party is Party.A
    assert d.submission_status == "not_started"
    assert d.as_submission() is None


def test_delegate_accepts_complete_elicitation(pence, monkeypatch):
    d = Delegate(party=Party.A)
    d.set_utility_json({"issues": []})                 # stub: elicitation result
    d.set_batna_pence(pence(3000))
    d.mark_submitted()
    sub = d.as_submission()
    assert isinstance(sub, DelegateSubmission)
    assert sub.party is Party.A
    assert sub.batna_pence == pence(3000)


def test_delegate_refuses_submission_without_utility_or_batna():
    d = Delegate(party=Party.A)
    with pytest.raises(RuntimeError, match="utility"):
        d.mark_submitted()


def test_two_delegates_do_not_cross_reference():
    a = Delegate(party=Party.A)
    b = Delegate(party=Party.B)
    assert_no_cross_access(a, b)  # must not raise


def test_firewall_catches_simulated_leak():
    a = Delegate(party=Party.A)
    b = Delegate(party=Party.B)
    # Simulate a bug: delegate A holds a direct reference to B's private state.
    from src.firewall import PrivateState
    a._leaked = PrivateState(owner="B", payload={"utility": 999})
    with pytest.raises(FirewallViolation):
        assert_no_cross_access(a, b)
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `pytest tests/test_delegate.py -v`
Expected: FAIL with `ImportError`.

- [ ] **Step 3: Write minimal implementation**

Create `src/delegate.py`:

```python
"""Delegate class: holds per-party private state, exposes a narrow mediator interface.

Per addendum D4 Layer 1, *all* sensitive per-party fields live inside
owner-tagged `PrivateState` containers. The class exposes only a
`DelegateSubmission` view to the mediator. The `PrivateState` wrapping is
load-bearing — `assert_no_cross_access` in tests detects leaks by walking
object graphs for PrivateState instances with the wrong owner. Raw
`dict`/`int` private fields would silently escape that check.

This module does NOT make LLM calls directly; those live in the Task 16/17
elicitation helpers. The Delegate composes those results into PrivateState.
"""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from src.firewall import PrivateState
from src.models import Party


SubmissionStatus = Literal["not_started", "in_progress", "submitted"]


class DelegateSubmission(BaseModel):
    """The view the mediator receives. No raw principal conversation."""
    model_config = ConfigDict(frozen=True)

    party: Party
    utility_json: dict[str, Any]       # structured UtilityFunction dump
    batna_pence: int


class Delegate:
    def __init__(self, party: Party):
        self.party: Party = party
        self.submission_status: SubmissionStatus = "not_started"
        # All sensitive fields wrapped in owner-tagged PrivateState so
        # assert_no_cross_access catches any cross-delegate leak.
        self._private_state: PrivateState = PrivateState(
            owner=party.value,
            payload={
                "utility_json": None,       # dict | None
                "batna_pence": None,        # int | None
                "transcript": [],           # list[dict]
            },
        )

    # Owner-scoped getters/setters — writing non-owner fields raises.
    def set_utility_json(self, utility_json: dict[str, Any]) -> None:
        self._private_state.payload["utility_json"] = utility_json

    def set_batna_pence(self, batna_pence: int) -> None:
        self._private_state.payload["batna_pence"] = batna_pence

    def _get_private(self) -> dict[str, Any]:
        return self._private_state.read_as(self.party.value)

    def start(self) -> None:
        self.submission_status = "in_progress"

    def mark_submitted(self) -> None:
        priv = self._get_private()
        if priv["utility_json"] is None:
            raise RuntimeError("Cannot submit: utility not elicited")
        if priv["batna_pence"] is None:
            raise RuntimeError("Cannot submit: batna not elicited")
        self.submission_status = "submitted"

    def as_submission(self) -> DelegateSubmission | None:
        if self.submission_status != "submitted":
            return None
        priv = self._get_private()
        return DelegateSubmission(
            party=self.party,
            utility_json=priv["utility_json"],
            batna_pence=priv["batna_pence"],
        )
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `pytest tests/test_delegate.py -v`
Expected: 5 passed.

- [ ] **Step 5: Commit**

```bash
git add src/delegate.py tests/test_delegate.py
git commit -m "feat(delegate): Delegate class with private state and DelegateSubmission view"
```

---

### Task 16: BATNA elicitation via LLM (`src/batna.py` part 2)

**Files:**
- Modify: `src/batna.py`
- Modify: `tests/test_batna.py`

Responsibility: LLM-driven BATNA elicitation. Accepts a `RoleClient`, a dispute-context dict, and a "principal responder" callable (`Principal.respond` from Chunk 3 — in Chunk 2 we test with a mock). Loads `prompts/delegate_batna.md`, fills it, calls the LLM, validates the JSON output against `BatnaInputs`.

- [ ] **Step 1: Write the failing test**

Append to `tests/test_batna.py`:

```python
from unittest.mock import MagicMock

from src.batna import BatnaInputs, elicit_batna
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
    with pytest.raises(ValueError, match="JSON"):
        elicit_batna(client, dispute_context={}, transcript=[])


def test_elicit_batna_retries_on_schema_violation_up_to_three_times():
    # Fake client returns invalid JSON twice, then valid JSON on the third call.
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
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `pytest tests/test_batna.py -v`
Expected: new tests FAIL with `ImportError` on `elicit_batna`.

- [ ] **Step 3: Write minimal implementation**

Append to `src/batna.py`:

```python
import json
from pathlib import Path

from pydantic import ValidationError

from src.clients import RoleClient


MAX_ELICITATION_RETRIES = 3

_BATNA_PROMPT_PATH = Path(__file__).parent.parent / "prompts" / "delegate_batna.md"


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
            model="claude-opus-4-7",
            max_tokens=2048,
            system=client.system_prompt_base,
            messages=messages,
            temperature=0.2,
        )
        text = response.content[0].text
        # Always record the assistant turn so retries alternate user/assistant.
        messages.append({"role": "assistant", "content": text})
        try:
            data = json.loads(text)
        except json.JSONDecodeError as e:
            last_error = ValueError(f"LLM returned invalid JSON on attempt {attempt+1}: {e}")
            messages.append({"role": "user", "content": "Your previous reply was not valid JSON. Return only the JSON object."})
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
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `pytest tests/test_batna.py -v`
Expected: 8 passed (4 prior + 4 new).

- [ ] **Step 5: Commit**

```bash
git add src/batna.py tests/test_batna.py
git commit -m "feat(batna): LLM-driven elicitation with retry on schema violation"
```

---

### Task 17: Preference elicitation via LLM (`src/delegate.py` part 2)

**Files:**
- Modify: `src/delegate.py`
- Modify: `tests/test_delegate.py`

Responsibility: LLM-driven preference elicitation. The delegate loads `prompts/delegate_elicit.md`, fills placeholders with the scenario's issue list, calls the LLM, validates the output against `UtilityFunction`. Like BATNA elicitation, retries up to 3 times on schema violation.

- [ ] **Step 1: Write the failing test**

Append to `tests/test_delegate.py`:

```python
import json
from unittest.mock import MagicMock

from src.clients import Role, RoleClient
from src.delegate import elicit_preferences
from src.models import IssueType
from src.utility import UtilityFunction


def _make_fake_client(reply: str) -> RoleClient:
    fake_anthropic = MagicMock()
    fake_anthropic.messages.create.return_value = MagicMock(content=[MagicMock(text=reply)])
    return RoleClient(role=Role.DELEGATE_A, anthropic=fake_anthropic, system_prompt_base="x")


def test_elicit_preferences_returns_validated_utility(pence):
    reply = json.dumps({
        "issues": [
            {
                "name": "payment_amount",
                "type": "monetary_anchor",
                "domain": ["0", "6000", "12000"],
                "value_map": {"0": 0, "6000": pence(6000), "12000": pence(12000)},
                "reservation_value_pence": pence(8500),
            }
        ]
    })
    client = _make_fake_client(reply)
    issues_spec = [{"name": "payment_amount", "type": "monetary_anchor",
                    "domain": ["0", "6000", "12000"]}]
    result = elicit_preferences(client, issues_spec=issues_spec, transcript=[])
    assert isinstance(result, UtilityFunction)
    assert len(result.issues) == 1
    assert result.issues[0].name == "payment_amount"
    assert result.issues[0].type is IssueType.MONETARY_ANCHOR


def test_elicit_preferences_retries_on_invalid_schema():
    bad = '{"issues": "not-a-list"}'
    good = json.dumps({"issues": []})
    fake_anthropic = MagicMock()
    fake_anthropic.messages.create.side_effect = [
        MagicMock(content=[MagicMock(text=bad)]),
        MagicMock(content=[MagicMock(text=good)]),
    ]
    client = RoleClient(role=Role.DELEGATE_A, anthropic=fake_anthropic, system_prompt_base="x")
    result = elicit_preferences(client, issues_spec=[], transcript=[])
    assert isinstance(result, UtilityFunction)
    assert fake_anthropic.messages.create.call_count == 2
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `pytest tests/test_delegate.py -v`
Expected: new tests FAIL with `ImportError` on `elicit_preferences`.

- [ ] **Step 3: Write minimal implementation**

Append to `src/delegate.py`:

```python
import json
from pathlib import Path

from pydantic import ValidationError

from src.clients import RoleClient
from src.utility import UtilityFunction


MAX_ELICITATION_RETRIES = 3

_ELICIT_PROMPT_PATH = Path(__file__).parent.parent / "prompts" / "delegate_elicit.md"


def _load_prompt(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def elicit_preferences(
    client: RoleClient,
    issues_spec: list[dict],
    transcript: list[dict],
) -> UtilityFunction:
    """Drive LLM preference elicitation; return a validated UtilityFunction.

    Retries up to MAX_ELICITATION_RETRIES on schema violations. Each retry
    appends the assistant's prior reply + a corrective user message so the
    message list strictly alternates user/assistant (required by Anthropic API).
    """
    prompt = _load_prompt(_ELICIT_PROMPT_PATH)
    filled = prompt.replace("{{issues_json}}", json.dumps(issues_spec)) \
                   .replace("{{conversation_so_far}}", json.dumps(transcript))
    messages: list[dict] = [{"role": "user", "content": filled}]
    last_error: Exception | None = None
    for attempt in range(MAX_ELICITATION_RETRIES):
        response = client.anthropic.messages.create(
            model="claude-opus-4-7",
            max_tokens=4096,
            system=client.system_prompt_base,
            messages=messages,
            temperature=0.2,
        )
        text = response.content[0].text
        messages.append({"role": "assistant", "content": text})
        try:
            data = json.loads(text)
        except json.JSONDecodeError as e:
            last_error = ValueError(f"invalid JSON: {e}")
            messages.append({"role": "user", "content": "Return only a valid JSON object."})
            continue
        try:
            return _utility_from_raw(data)
        except (ValidationError, KeyError, ValueError) as e:
            last_error = e
            messages.append({
                "role": "user",
                "content": f"Schema error: {e}. Correct and return only the JSON."
            })
    raise ValueError(f"Did not produce a valid UtilityFunction after {MAX_ELICITATION_RETRIES} attempts: {last_error}")


def _utility_from_raw(data: dict) -> UtilityFunction:
    """Build a UtilityFunction from raw LLM JSON (validates types)."""
    from src.models import IssueType, OutcomeValue
    from src.utility import IssueDefinition, ValueMap

    issues_raw = data.get("issues")
    if not isinstance(issues_raw, list):
        raise ValueError("'issues' must be a list")
    issues: list[IssueDefinition] = []
    for raw in issues_raw:
        domain = [OutcomeValue.from_raw(v) for v in raw["domain"]]
        vm = ValueMap(entries=raw["value_map"])
        issues.append(
            IssueDefinition(
                name=raw["name"],
                type=IssueType(raw["type"]),
                domain=domain,
                value_map=vm,
                reservation_value_pence=int(raw["reservation_value_pence"]),
            )
        )
    return UtilityFunction(issues=issues)
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `pytest tests/test_delegate.py -v`
Expected: 7 passed (5 prior + 2 new).

- [ ] **Step 5: Commit**

```bash
git add src/delegate.py tests/test_delegate.py
git commit -m "feat(delegate): LLM-driven preference elicitation with retry"
```

---

### Task 18: End-of-chunk verification

- [ ] **Step 1: Run full test suite**

Run: `pytest -v`
Expected: all tests pass (target ~46: Chunk 1 produced ~20; Chunk 2 adds ~26 — 4 firewall + 4 clients + 9 batna + 2 personas + 7 delegate).

- [ ] **Step 2: Confirm git log**

Run: `git log --oneline`
Expected: ~16 commits on `main`.

- [ ] **Step 3: Chunk 2 done**

Before proceeding to Chunk 3, confirm:
- Firewall primitives in place; `test_firewall.py` + `test_delegate.py` both exercise `assert_no_cross_access`.
- Five role-scoped Anthropic clients available via `get_client_for_role`.
- `BatnaInputs` + `compute_batna` + `elicit_batna` all work; retries bounded at 3.
- `PersonaDefinition` + related Pydantic schemas validated.
- `Delegate` class + `elicit_preferences` drive LLM elicitation with mockable client.
- No mediator, no scenarios/sme_payment.py, no session state, no rationale.

---
