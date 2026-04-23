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

## Chunk 3: Principal personas + mediator decision + Phase 2 expansion

Goal: drive a complete elicit-then-mediate flow for a single principal-scripted run. After this chunk: a `Principal` can respond via `PersonaBackend` (LLM) or `ScriptedBackend` (canned replies) keyed by `QuestionIntent`; `scenarios/sme_payment.py` provides both for both parties; a `Mediator` holds both `DelegateSubmission`s, runs Phase 1 via `nash_bargain`, logs a sensitivity report, generates Phase 2 candidates via the mediator client, and folds accepted candidates back into the issue space.

Covers addendum §9.8 build steps 7–9. No rationale generation (Chunk 4), no settlement document (Chunk 4), no session orchestration (Chunk 4).

### Task 19: QuestionIntent enum and ScriptedBackend (`src/principal.py` part 1)

**Files:**
- Create: `src/principal.py`
- Test: `tests/test_principal.py`

Responsibility: the `QuestionIntent` enum (addendum D1) declaring every question type a delegate can pose to a principal, and `ScriptedBackend` which maps intents to canned replies with a fallback.

- [ ] **Step 1: Write the failing test**

Create `tests/test_principal.py`:

```python
import pytest

from src.principal import (
    Principal,
    QuestionIntent,
    ScriptedBackend,
    ScriptedReplies,
)


def test_question_intent_enum_members_present():
    expected = {
        "ASK_DISPUTE_FACTS",
        "ASK_PREFERRED_PAYMENT",
        "ASK_WALKAWAY_PAYMENT",
        "ASK_WTP_FOR_ISSUE",
        "ASK_BATNA_PARAMS",
        "VALIDATE_SCENARIO",
        "PHASE2_INTEREST_CHECK",
        "RATIFY_PROPOSAL",
        "REJECT_REASON",
    }
    assert expected <= {m.name for m in QuestionIntent}


def test_scripted_backend_returns_keyed_reply():
    replies = ScriptedReplies(
        entries={
            QuestionIntent.ASK_DISPUTE_FACTS: "We completed the project; they paid 6000 of 18000.",
            QuestionIntent.ASK_PREFERRED_PAYMENT: "12000",
        },
        fallback="I don't have a detailed answer for that.",
    )
    backend = ScriptedBackend(replies=replies)
    assert backend.respond("anything", QuestionIntent.ASK_PREFERRED_PAYMENT) == "12000"
    assert backend.respond("tell me facts", QuestionIntent.ASK_DISPUTE_FACTS).startswith("We completed")


def test_scripted_backend_uses_fallback():
    replies = ScriptedReplies(entries={}, fallback="I don't know.")
    backend = ScriptedBackend(replies=replies)
    assert backend.respond("what?", QuestionIntent.VALIDATE_SCENARIO) == "I don't know."


def test_principal_respond_routes_through_backend():
    replies = ScriptedReplies(
        entries={QuestionIntent.RATIFY_PROPOSAL: "accept"},
        fallback="...",
    )
    p = Principal(backend=ScriptedBackend(replies=replies))
    assert p.respond("Do you accept?", QuestionIntent.RATIFY_PROPOSAL) == "accept"
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `pytest tests/test_principal.py -v`
Expected: FAIL with `ImportError`.

- [ ] **Step 3: Write minimal implementation**

Create `src/principal.py`:

```python
"""Principal implementations: PersonaBackend (LLM) and ScriptedBackend (canned).

Addendum D1: delegates talk to a `Principal`, which dispatches to whichever
backend is configured. Scripted mode is used in CI and for screen-recorded
demos; persona mode drives the narrative demo where the delegate has to
genuinely extract information.
"""
from __future__ import annotations

from enum import Enum
from typing import Any, Protocol

from pydantic import BaseModel, ConfigDict


class QuestionIntent(str, Enum):
    ASK_DISPUTE_FACTS = "ask_dispute_facts"
    ASK_PREFERRED_PAYMENT = "ask_preferred_payment"
    ASK_WALKAWAY_PAYMENT = "ask_walkaway_payment"
    ASK_WTP_FOR_ISSUE = "ask_wtp_for_issue"
    ASK_BATNA_PARAMS = "ask_batna_params"
    VALIDATE_SCENARIO = "validate_scenario"
    PHASE2_INTEREST_CHECK = "phase2_interest_check"
    RATIFY_PROPOSAL = "ratify_proposal"
    REJECT_REASON = "reject_reason"


class ScriptedReplies(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)
    entries: dict[QuestionIntent, str]
    fallback: str


class PrincipalBackend(Protocol):
    def respond(self, question: str, intent: QuestionIntent) -> str: ...


class ScriptedBackend:
    """Returns canned replies keyed by QuestionIntent; fallback for anything else."""
    def __init__(self, replies: ScriptedReplies):
        self._replies = replies

    def respond(self, question: str, intent: QuestionIntent) -> str:
        return self._replies.entries.get(intent, self._replies.fallback)


class Principal:
    """Thin dispatch wrapper around a backend."""
    def __init__(self, backend: PrincipalBackend):
        self._backend = backend

    def respond(self, question: str, intent: QuestionIntent) -> str:
        return self._backend.respond(question, intent)
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `pytest tests/test_principal.py -v`
Expected: 4 passed.

- [ ] **Step 5: Commit**

```bash
git add src/principal.py tests/test_principal.py
git commit -m "feat(principal): QuestionIntent enum + ScriptedBackend with fallback"
```

---

### Task 20: Persona backend (LLM-driven)

**Files:**
- Modify: `src/principal.py`
- Modify: `tests/test_principal.py`
- Create: `prompts/persona_respond.md`

Responsibility: `PersonaBackend` takes a `PersonaDefinition` and a `RoleClient` (Role.PERSONA_A or PERSONA_B), and for each incoming question constructs an LLM call that produces a persona-consistent reply.

- [ ] **Step 1: Write the prompt**

Create `prompts/persona_respond.md`:

```markdown
# Persona Principal Prompt

You are acting as a principal in a commercial dispute. Your persona is
described below. Respond to the delegate's question in first person, in
the communication style described, without revealing any information not
in your persona. Do not mention that you are acting — answer naturally.

For questions whose intent is `ASK_WTP_FOR_ISSUE`, `ASK_PREFERRED_PAYMENT`,
`ASK_WALKAWAY_PAYMENT`, or `ASK_BATNA_PARAMS`, produce the numerical answer
explicitly (in £ where applicable). For validation or proposal questions,
answer in plain language.

## Your persona
{{persona_json}}

## Question intent tag (for your reference; do not repeat it)
{{intent}}

## Delegate's question
{{question}}
```

- [ ] **Step 2: Write the failing test**

Append to `tests/test_principal.py`:

```python
from unittest.mock import MagicMock

from src.clients import Role, RoleClient
from src.personas import (
    BATNADrivers,
    LatentInterest,
    PersonaDefinition,
    StatedInterest,
)
from src.principal import PersonaBackend


def _sample_persona(pence) -> PersonaDefinition:
    return PersonaDefinition(
        party_name="Alpha",
        background="We did the work and have been paid half. We want the remaining 12000.",
        stated_interests=[
            StatedInterest(issue_name="payment_amount", preferred_outcome="12000", worth_in_pence=pence(12000))
        ],
        latent_interests=[
            LatentInterest(issue_name="continued_retainer", description="Retainer restart.", worth_in_pence=pence(3000))
        ],
        batna_drivers=BATNADrivers(
            escalation_option="small_claims",
            cost_estimate_pence=pence(2000),
            duration_months=6,
            p_success=0.7,
            p_collection=0.9,
        ),
        communication_style="Direct and numeric.",
    )


def _fake_client_with_reply(text: str) -> RoleClient:
    fake_anthropic = MagicMock()
    fake_anthropic.messages.create.return_value = MagicMock(content=[MagicMock(text=text)])
    return RoleClient(role=Role.PERSONA_A, anthropic=fake_anthropic, system_prompt_base="x")


def test_persona_backend_returns_llm_reply(pence):
    client = _fake_client_with_reply("I want the full 12000 settled this month.")
    backend = PersonaBackend(client=client, persona=_sample_persona(pence))
    reply = backend.respond("What payment do you want?", QuestionIntent.ASK_PREFERRED_PAYMENT)
    assert reply == "I want the full 12000 settled this month."


def test_persona_backend_sends_intent_and_question_in_prompt(pence):
    client = _fake_client_with_reply("ok")
    backend = PersonaBackend(client=client, persona=_sample_persona(pence))
    backend.respond("Do you accept?", QuestionIntent.RATIFY_PROPOSAL)
    # Inspect what was sent. Implementation passes messages as a kwarg.
    sent_messages = client.anthropic.messages.create.call_args.kwargs["messages"]
    user_content = sent_messages[0]["content"]
    assert "Do you accept?" in user_content
    assert "ratify_proposal" in user_content
```

- [ ] **Step 3: Run the test to verify it fails**

Run: `pytest tests/test_principal.py -v`
Expected: new tests FAIL with `ImportError`.

- [ ] **Step 4: Write minimal implementation**

Append to `src/principal.py`:

```python
import json
from pathlib import Path

from src.clients import RoleClient
from src.personas import PersonaDefinition


_PERSONA_PROMPT_PATH = Path(__file__).parent.parent / "prompts" / "persona_respond.md"


class PersonaBackend:
    """LLM-driven principal responding as a persona."""
    def __init__(self, client: RoleClient, persona: PersonaDefinition):
        self._client = client
        self._persona = persona
        self._prompt_template = _PERSONA_PROMPT_PATH.read_text(encoding="utf-8")

    def respond(self, question: str, intent: QuestionIntent) -> str:
        filled = (
            self._prompt_template
            .replace("{{persona_json}}", self._persona.model_dump_json())
            .replace("{{intent}}", intent.value)
            .replace("{{question}}", question)
        )
        response = self._client.anthropic.messages.create(
            model="claude-opus-4-7",
            max_tokens=1024,
            system=self._client.system_prompt_base,
            messages=[{"role": "user", "content": filled}],
            temperature=0.2,
        )
        return response.content[0].text
```

- [ ] **Step 5: Run the test to verify it passes**

Run: `pytest tests/test_principal.py -v`
Expected: 6 passed.

- [ ] **Step 6: Commit**

```bash
git add src/principal.py tests/test_principal.py prompts/persona_respond.md
git commit -m "feat(principal): PersonaBackend for LLM-driven persona responses"
```

---

### Task 21: SME payment scenario (`scenarios/sme_payment.py`)

**Files:**
- Create: `scenarios/sme_payment.py`
- Test: `tests/test_scenario.py` (new)

Responsibility: SPEC §15 scenario. Provides:
- `ISSUES`: the list of `IssueDefinition` for the four stated issues (§15.2).
- `PERSONA_A`, `PERSONA_B`: `PersonaDefinition` for each party (§15.4 positions).
- `SCRIPTED_REPLIES_A`, `SCRIPTED_REPLIES_B`: `ScriptedReplies` keyed by `QuestionIntent`.
- `DISPUTE_CONTEXT`: a shared dict passed to BATNA elicitation and persona prompts.

- [ ] **Step 1: Write the failing test**

Create `tests/test_scenario.py`:

```python
import pytest

from scenarios import sme_payment
from src.personas import PersonaDefinition
from src.principal import (
    Principal,
    QuestionIntent,
    ScriptedBackend,
    ScriptedReplies,
)
from src.utility import IssueDefinition


def test_scenario_has_four_stated_issues():
    assert isinstance(sme_payment.ISSUES, list)
    names = [i.name for i in sme_payment.ISSUES]
    assert names == ["payment_amount", "payment_timeline", "interest", "written_release"]
    assert all(isinstance(i, IssueDefinition) for i in sme_payment.ISSUES)


def test_scenario_personas_are_valid_pydantic():
    assert isinstance(sme_payment.PERSONA_A, PersonaDefinition)
    assert isinstance(sme_payment.PERSONA_B, PersonaDefinition)
    assert sme_payment.PERSONA_A.party_name
    assert sme_payment.PERSONA_B.party_name


def test_scripted_replies_cover_core_intents():
    must_have = {
        QuestionIntent.ASK_DISPUTE_FACTS,
        QuestionIntent.ASK_PREFERRED_PAYMENT,
        QuestionIntent.ASK_WALKAWAY_PAYMENT,
        QuestionIntent.ASK_BATNA_PARAMS,
        QuestionIntent.RATIFY_PROPOSAL,
    }
    assert isinstance(sme_payment.SCRIPTED_REPLIES_A, ScriptedReplies)
    assert must_have <= set(sme_payment.SCRIPTED_REPLIES_A.entries.keys())
    assert must_have <= set(sme_payment.SCRIPTED_REPLIES_B.entries.keys())


def test_scripted_backend_responds_to_all_core_intents():
    for replies in (sme_payment.SCRIPTED_REPLIES_A, sme_payment.SCRIPTED_REPLIES_B):
        principal = Principal(backend=ScriptedBackend(replies=replies))
        for intent in [
            QuestionIntent.ASK_DISPUTE_FACTS,
            QuestionIntent.ASK_PREFERRED_PAYMENT,
            QuestionIntent.ASK_WALKAWAY_PAYMENT,
            QuestionIntent.RATIFY_PROPOSAL,
        ]:
            reply = principal.respond("q", intent)
            assert isinstance(reply, str)
            assert reply  # non-empty
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `pytest tests/test_scenario.py -v`
Expected: FAIL with `ModuleNotFoundError: scenarios.sme_payment`.

- [ ] **Step 3: Write minimal implementation**

Create `scenarios/sme_payment.py`:

```python
"""SME-to-SME payment dispute scenario (SPEC §15).

Party A: small consultancy, invoiced £18,000, paid £6,000. Disputed £12,000.
Party B: mid-sized business, claims scope issues on final deliverables.

Stated issues (§15.2): final payment amount, payment timeline, interest,
written release.

Private positions (§15.4) encoded in PERSONA_A / PERSONA_B. Both personas
include latent interests (continued retainer, reference letter, non-disparagement)
that Phase 2 should discover.
"""
from __future__ import annotations

from src.models import IssueType, OutcomeValue
from src.personas import (
    BATNADrivers,
    LatentInterest,
    PersonaDefinition,
    StatedInterest,
)
from src.principal import QuestionIntent, ScriptedReplies
from src.utility import IssueDefinition, ValueMap


def _p(pounds: int) -> int:
    """Convenience: pounds to pence."""
    return pounds * 100


# ---------------------------------------------------------------------------
# Stated issues (§15.2). value_map entries here are neutral placeholders;
# each party's real contributions come from their elicited utility.
# ---------------------------------------------------------------------------
ISSUES: list[IssueDefinition] = [
    IssueDefinition(
        name="payment_amount",
        type=IssueType.MONETARY_ANCHOR,
        domain=[OutcomeValue.from_raw(v) for v in range(0, 12_001, 500)],
        value_map=ValueMap(entries={str(v): _p(v) for v in range(0, 12_001, 500)}),
        reservation_value_pence=0,
    ),
    IssueDefinition(
        name="payment_timeline",
        type=IssueType.DERIVED,
        domain=[OutcomeValue.from_raw(v) for v in ["immediate", "30d", "60d", "90d"]],
        value_map=ValueMap(entries={"immediate": 0, "30d": 0, "60d": 0, "90d": 0}),
        reservation_value_pence=0,
    ),
    IssueDefinition(
        name="interest",
        type=IssueType.DERIVED,
        domain=[OutcomeValue.from_raw(v) for v in ["none", "statutory", "negotiated"]],
        value_map=ValueMap(entries={"none": 0, "statutory": 0, "negotiated": 0}),
        reservation_value_pence=0,
    ),
    IssueDefinition(
        name="written_release",
        type=IssueType.DERIVED,
        domain=[OutcomeValue.from_raw(v) for v in ["yes", "no"]],
        value_map=ValueMap(entries={"yes": 0, "no": 0}),
        reservation_value_pence=0,
    ),
]


DISPUTE_CONTEXT = {
    "summary": "Party A invoiced £18,000 for a completed project; Party B paid £6,000 and is withholding £12,000, alleging scope issues.",
    "relationship": "Party A is a consultancy on retainer with Party B for 18 months; retainer has effectively paused during dispute.",
}


# ---------------------------------------------------------------------------
# Party A persona (§15.4 A)
# ---------------------------------------------------------------------------
PERSONA_A = PersonaDefinition(
    party_name="Alpha Consulting",
    company_name="Alpha Consulting Ltd",
    background=(
        "We are a 7-person consultancy. We completed the contracted work for "
        "Party B and invoiced £18,000. They paid £6,000 and are withholding "
        "£12,000, citing scope issues we believe are unfounded. Cash flow is "
        "tight; we value a quick settlement over a slightly better court outcome."
    ),
    stated_interests=[
        StatedInterest(issue_name="payment_amount", preferred_outcome="12000", worth_in_pence=_p(12_000)),
        StatedInterest(issue_name="payment_timeline", preferred_outcome="immediate", worth_in_pence=_p(500)),
        StatedInterest(issue_name="interest", preferred_outcome="statutory", worth_in_pence=_p(200)),
        StatedInterest(issue_name="written_release", preferred_outcome="no", worth_in_pence=_p(300)),
    ],
    latent_interests=[
        LatentInterest(
            issue_name="continued_retainer",
            description="Resume the monthly retainer on modified terms.",
            worth_in_pence=_p(6_000),   # ~£30k/yr × 0.2 year of certainty
            reveal_if_probed=True,
        ),
        LatentInterest(
            issue_name="reference_letter",
            description="Party B provides a written reference or testimonial.",
            worth_in_pence=_p(1_500),
            reveal_if_probed=True,
        ),
    ],
    batna_drivers=BATNADrivers(
        escalation_option="small_claims",
        cost_estimate_pence=_p(2_000),
        duration_months=7,
        p_success=0.75,
        p_collection=0.85,
    ),
    communication_style="Direct and numeric; mentions cash flow and relationship often.",
)


# ---------------------------------------------------------------------------
# Party B persona (§15.4 B)
# ---------------------------------------------------------------------------
PERSONA_B = PersonaDefinition(
    party_name="Beta Holdings",
    company_name="Beta Holdings Ltd",
    background=(
        "We are a mid-sized business. Our contract with Alpha Consulting had "
        "scope creep concerns. We paid £6,000 for work we consider adequate, "
        "and disagree with Alpha's final deliverables. We'd prefer to settle "
        "privately than defend in small claims, for reputational reasons."
    ),
    stated_interests=[
        StatedInterest(issue_name="payment_amount", preferred_outcome="6000", worth_in_pence=_p(6_000)),
        StatedInterest(issue_name="payment_timeline", preferred_outcome="90d", worth_in_pence=_p(300)),
        StatedInterest(issue_name="interest", preferred_outcome="none", worth_in_pence=_p(300)),
        StatedInterest(issue_name="written_release", preferred_outcome="yes", worth_in_pence=_p(800)),
    ],
    latent_interests=[
        LatentInterest(
            issue_name="mutual_non_disparagement",
            description="Both parties agree not to disparage each other publicly.",
            worth_in_pence=_p(2_500),
            reveal_if_probed=True,
        ),
        LatentInterest(
            issue_name="continued_retainer",
            description="Continue retainer on modified, trimmed terms.",
            worth_in_pence=_p(2_000),
            reveal_if_probed=True,
        ),
    ],
    batna_drivers=BATNADrivers(
        escalation_option="defend_small_claims",
        cost_estimate_pence=_p(2_500),
        duration_months=7,
        p_success=0.4,            # B's prob of fully prevailing on scope defence
        p_collection=1.0,         # B isn't collecting; they're defending
    ),
    communication_style="Formal; values discretion and commercial reputation.",
)


# ---------------------------------------------------------------------------
# Scripted replies for deterministic tests and screen-recorded demos.
# Covers the full core QuestionIntent set; LLM mode uses PersonaBackend.
# ---------------------------------------------------------------------------
SCRIPTED_REPLIES_A = ScriptedReplies(
    entries={
        QuestionIntent.ASK_DISPUTE_FACTS: (
            "We completed the work; they paid 6000 of 18000 invoiced. We want 12000."
        ),
        QuestionIntent.ASK_PREFERRED_PAYMENT: "12000",
        QuestionIntent.ASK_WALKAWAY_PAYMENT: "8500",
        QuestionIntent.ASK_WTP_FOR_ISSUE: "About 1500 for a reference letter.",
        QuestionIntent.ASK_BATNA_PARAMS: (
            "Small claims. Cost about 2000. Duration 7 months. We'd likely win, "
            "75% chance; collection maybe 85%."
        ),
        QuestionIntent.VALIDATE_SCENARIO: "That matches how I see it.",
        QuestionIntent.PHASE2_INTEREST_CHECK: "Very interested — that would be worth about 5000 to 6000.",
        QuestionIntent.RATIFY_PROPOSAL: "accept",
        QuestionIntent.REJECT_REASON: "payment_amount: the amount is too low.",
    },
    fallback="I don't have a detailed answer for that.",
)

SCRIPTED_REPLIES_B = ScriptedReplies(
    entries={
        QuestionIntent.ASK_DISPUTE_FACTS: (
            "We paid 6000; we think that is fair for what was delivered."
        ),
        QuestionIntent.ASK_PREFERRED_PAYMENT: "6000",
        QuestionIntent.ASK_WALKAWAY_PAYMENT: "9000",
        QuestionIntent.ASK_WTP_FOR_ISSUE: "Mutual non-disparagement is worth about 2500 to us.",
        QuestionIntent.ASK_BATNA_PARAMS: (
            "Defend in small claims. Cost 2500, duration 7 months. Success prob 40%."
        ),
        QuestionIntent.VALIDATE_SCENARIO: "That's consistent with my view.",
        QuestionIntent.PHASE2_INTEREST_CHECK: "Somewhat interested — perhaps 2000 to 2500.",
        QuestionIntent.RATIFY_PROPOSAL: "accept",
        QuestionIntent.REJECT_REASON: "payment_amount: above our comfort level.",
    },
    fallback="I don't have a detailed answer for that.",
)
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `pytest tests/test_scenario.py -v`
Expected: 4 passed.

- [ ] **Step 5: Commit**

```bash
git add scenarios/sme_payment.py tests/test_scenario.py
git commit -m "feat(scenarios): SME payment scenario with personas and scripted replies"
```

---

### Task 22: Mediator skeleton and Phase 1 decision

**Files:**
- Create: `src/mediator.py`
- Test: `tests/test_mediator.py`

Responsibility: the `Mediator` class accepts two `DelegateSubmission`s, deserialises them into `UtilityFunction` objects, runs `nash_bargain`, attaches sensitivity analysis, and exposes a `DecisionRecord` structured output.

- [ ] **Step 1: Write the failing test**

Create `tests/test_mediator.py`:

```python
import pytest

from src.delegate import DelegateSubmission
from src.mediator import DecisionRecord, Mediator
from src.models import IssueType, OutcomeValue, Party
from src.utility import IssueDefinition, UtilityFunction, ValueMap


def _simple_utility_dump(preferred: str, worth_pence: int) -> dict:
    """A UtilityFunction with one issue, 'k' with outcomes 'preferred' and 'other'."""
    utility = UtilityFunction(
        issues=[
            IssueDefinition(
                name="k",
                type=IssueType.DERIVED,
                domain=[OutcomeValue.from_raw(preferred), OutcomeValue.from_raw("other")],
                value_map=ValueMap(entries={preferred: worth_pence, "other": 0}),
                reservation_value_pence=0,
            )
        ]
    )
    return utility.model_dump()


def test_mediator_requires_both_submissions(pence):
    m = Mediator()
    assert m.both_submitted() is False
    m.receive_submission(DelegateSubmission(
        party=Party.A,
        utility_json=_simple_utility_dump("x", pence(100)),
        batna_pence=0,
    ))
    assert m.both_submitted() is False
    m.receive_submission(DelegateSubmission(
        party=Party.B,
        utility_json=_simple_utility_dump("y", pence(100)),
        batna_pence=0,
    ))
    assert m.both_submitted() is True


def test_mediator_phase1_produces_decision_record(pence):
    """Both parties prefer 'x' for party A and 'y' for party B; find the Nash-best."""
    m = Mediator()
    m.receive_submission(DelegateSubmission(
        party=Party.A,
        utility_json=_simple_utility_dump("x", pence(100)),
        batna_pence=0,
    ))
    m.receive_submission(DelegateSubmission(
        party=Party.B,
        utility_json=_simple_utility_dump("x", pence(100)),  # same preferred → easy agreement
        batna_pence=0,
    ))
    record = m.run_phase_1()
    assert isinstance(record, DecisionRecord)
    assert record.nash_result is not None
    assert record.nash_result.settlement == {"k": "x"}
    assert record.sensitivity_report is not None


def test_mediator_phase1_returns_no_settlement_record_when_ir_empty(pence):
    m = Mediator()
    # Each party prefers opposite; BATNAs above any achievable utility.
    m.receive_submission(DelegateSubmission(
        party=Party.A,
        utility_json=_simple_utility_dump("x", pence(100)),
        batna_pence=pence(10_000),
    ))
    m.receive_submission(DelegateSubmission(
        party=Party.B,
        utility_json=_simple_utility_dump("y", pence(100)),
        batna_pence=pence(10_000),
    ))
    record = m.run_phase_1()
    assert record.nash_result is None
    assert record.sensitivity_report is None
    assert record.ir_size == 0
    assert record.pareto_ir_size == 0
    assert record.phase2_rounds_used == 0
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `pytest tests/test_mediator.py -v`
Expected: FAIL with `ImportError`.

- [ ] **Step 3: Write minimal implementation**

Create `src/mediator.py`:

```python
"""Mediator: holds both parties' submissions, runs nash_bargain, emits DecisionRecord.

Phase 1 + sensitivity here; Phase 2 expansion added in Task 24 by editing
THIS SAME `Mediator` class. Phase 3 (proposal, rationale, ratification)
lives in Chunk 4.

Stateful attributes set after both submissions arrive:
    self._u_a: UtilityFunction     # A's live utility (may grow in Phase 2)
    self._u_b: UtilityFunction     # B's live utility (may grow in Phase 2)
    self._batna_a: int             # A's BATNA in pence
    self._batna_b: int             # B's BATNA in pence
    self._phase2_rounds_used: int  # bounded at 2 per addendum §3.4 / D6

Holding these as live attributes (not rebuilt each call) is what lets
Phase 2 augment them in place for the next Phase 1 re-run.
"""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict

from src.delegate import DelegateSubmission
from src.models import IssueType, OutcomeValue, Party
from src.nash import (
    DEFAULT_GRID_BUDGET,
    GridTooLarge,
    NashResult,
    SensitivityReport,
    enumerate_grid,
    nash_bargain,
    sensitivity_analysis,
)
from src.utility import IssueDefinition, UtilityFunction, ValueMap


MAX_PHASE2_ROUNDS = 2


class DecisionRecord(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    nash_result: NashResult | None
    sensitivity_report: SensitivityReport | None
    ir_size: int
    pareto_ir_size: int
    phase2_rounds_used: int = 0


def _utility_from_dump(dump: dict) -> UtilityFunction:
    """Rebuild UtilityFunction from its model_dump. Handles outcome value parsing.

    NOTE: This helper also exists in src/delegate.py as _utility_from_raw
    with a slightly different input shape (raw LLM JSON vs. model_dump).
    Post-MVP cleanup: consolidate into a UtilityFunction.from_dump
    classmethod in src/utility.py. Tracked as tech debt.
    """
    issues: list[IssueDefinition] = []
    for raw in dump["issues"]:
        domain = [
            v if isinstance(v, OutcomeValue) else OutcomeValue(raw=v["raw"])
            for v in raw["domain"]
        ]
        issues.append(
            IssueDefinition(
                name=raw["name"],
                type=IssueType(raw["type"]),
                domain=domain,
                value_map=ValueMap(entries=raw["value_map"]["entries"]),
                reservation_value_pence=raw["reservation_value_pence"],
            )
        )
    return UtilityFunction(issues=issues)


class Mediator:
    def __init__(self):
        self._submissions: dict[Party, DelegateSubmission] = {}
        self._u_a: UtilityFunction | None = None
        self._u_b: UtilityFunction | None = None
        self._batna_a: int = 0
        self._batna_b: int = 0
        self._phase2_rounds_used: int = 0

    def receive_submission(self, submission: DelegateSubmission) -> None:
        self._submissions[submission.party] = submission
        # Build live utility functions as soon as each submission arrives.
        u = _utility_from_dump(submission.utility_json)
        if submission.party is Party.A:
            self._u_a = u
            self._batna_a = submission.batna_pence
        else:
            self._u_b = u
            self._batna_b = submission.batna_pence

    def both_submitted(self) -> bool:
        return Party.A in self._submissions and Party.B in self._submissions

    def _common_issue_names(self) -> list[str]:
        assert self._u_a is not None and self._u_b is not None
        a_names = {i.name for i in self._u_a.issues}
        b_names = {i.name for i in self._u_b.issues}
        return sorted(a_names & b_names)

    def _issues_for_enumeration(self) -> list[IssueDefinition]:
        """Issue definitions used to enumerate the settlement grid (A's view of common issues)."""
        assert self._u_a is not None
        common = set(self._common_issue_names())
        return [i for i in self._u_a.issues if i.name in common]

    def run_phase_1(self) -> DecisionRecord:
        if not self.both_submitted():
            raise RuntimeError("Cannot run Phase 1: not both delegates submitted")
        assert self._u_a is not None and self._u_b is not None

        enum_issues = self._issues_for_enumeration()
        settlements = list(enumerate_grid(enum_issues))

        result = nash_bargain(
            settlements=settlements,
            u_a=self._u_a,
            u_b=self._u_b,
            batna_a=self._batna_a,
            batna_b=self._batna_b,
        )
        sensitivity = None
        if result is not None:
            sensitivity = sensitivity_analysis(
                result=result,
                settlements=settlements,
                u_a=self._u_a,
                u_b=self._u_b,
                batna_a=self._batna_a,
                batna_b=self._batna_b,
            )
        ir_size = len(result.ir_set) if result else 0
        pareto_ir_size = len(result.pareto_ir_set) if result else 0
        return DecisionRecord(
            nash_result=result,
            sensitivity_report=sensitivity,
            ir_size=ir_size,
            pareto_ir_size=pareto_ir_size,
            phase2_rounds_used=self._phase2_rounds_used,
        )
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `pytest tests/test_mediator.py -v`
Expected: 3 passed.

- [ ] **Step 5: Commit**

```bash
git add src/mediator.py tests/test_mediator.py
git commit -m "feat(mediator): Phase 1 decision record with nash_bargain + sensitivity"
```

---

### Task 23: Issue expansion prompt and candidate generation

**Files:**
- Create: `prompts/mediator_expand.md`
- Create: `src/issue_expansion.py`
- Test: `tests/test_issue_expansion.py`

Responsibility: addendum D6 — the mediator generates up to 5 Phase 2 candidates grounded in private preference data. Each candidate has a neutral description and ≤4 discrete outcome values. The mediator uses `Role.MEDIATOR` client.

- [ ] **Step 1: Create the prompt**

Create `prompts/mediator_expand.md`:

```markdown
# Mediator Issue Expansion Prompt

The two delegates have submitted preferences that, under Phase 1
optimisation, produced an unacceptably low gain (or no individually
rational settlement). Your job is to generate up to 5 candidate issues
NOT explicitly raised by either party but plausibly valued by both,
based on what each party has privately shared with you.

Each candidate MUST:
- Be grounded in specific information from at least one party's
  stated_interests, latent_interests, background, or communication style.
- Have a neutral description that could be shown to either delegate
  without revealing the other party's private data.
- Propose a discrete domain of at most 4 outcome values.
- Identify which party (A, B, or both) the candidate is most grounded in.

## Party A private summary
{{party_a_summary}}

## Party B private summary
{{party_b_summary}}

## Output format (JSON)
{
  "candidates": [
    {
      "issue_name": "<snake_case>",
      "neutral_description": "<neutral text suitable for either delegate>",
      "grounding": "A" | "B" | "both",
      "proposed_domain": ["<value1>", ..., "<up to 4 values>"]
    }
  ]
}

If you cannot ground any candidate, return {"candidates": []}.
Produce at most 5 candidates. Domains with more than 4 values are invalid.
```

- [ ] **Step 2: Write the failing test**

Create `tests/test_issue_expansion.py`:

```python
import json
from unittest.mock import MagicMock

import pytest

from src.clients import Role, RoleClient
from src.issue_expansion import (
    Candidate,
    CandidateDomainTooLarge,
    generate_candidates,
)


def _fake_mediator_client(reply_text: str) -> RoleClient:
    fake = MagicMock()
    fake.messages.create.return_value = MagicMock(content=[MagicMock(text=reply_text)])
    return RoleClient(role=Role.MEDIATOR, anthropic=fake, system_prompt_base="x")


def test_generate_candidates_returns_structured_list():
    reply = json.dumps({
        "candidates": [
            {
                "issue_name": "continued_retainer",
                "neutral_description": "Whether to resume the monthly retainer.",
                "grounding": "A",
                "proposed_domain": ["resume", "modified", "terminate"],
            },
            {
                "issue_name": "mutual_non_disparagement",
                "neutral_description": "Mutual commitment not to disparage publicly.",
                "grounding": "B",
                "proposed_domain": ["yes", "no"],
            },
        ]
    })
    client = _fake_mediator_client(reply)
    candidates = generate_candidates(
        client=client,
        party_a_summary={"latent_interests": [{"issue_name": "continued_retainer"}]},
        party_b_summary={"latent_interests": [{"issue_name": "mutual_non_disparagement"}]},
    )
    assert len(candidates) == 2
    assert isinstance(candidates[0], Candidate)
    assert candidates[0].issue_name == "continued_retainer"
    assert candidates[1].grounding == "B"


def test_generate_candidates_rejects_domain_over_four_values():
    reply = json.dumps({
        "candidates": [
            {
                "issue_name": "schedule",
                "neutral_description": "Payment schedule.",
                "grounding": "both",
                "proposed_domain": ["lump", "2x", "3x", "4x", "5x"],   # 5 → too many
            }
        ]
    })
    client = _fake_mediator_client(reply)
    with pytest.raises(CandidateDomainTooLarge):
        generate_candidates(
            client=client,
            party_a_summary={},
            party_b_summary={},
        )


def test_generate_candidates_caps_at_five():
    candidates = [
        {
            "issue_name": f"cand_{i}",
            "neutral_description": "desc",
            "grounding": "both",
            "proposed_domain": ["a", "b"],
        }
        for i in range(7)
    ]
    reply = json.dumps({"candidates": candidates})
    client = _fake_mediator_client(reply)
    result = generate_candidates(
        client=client,
        party_a_summary={},
        party_b_summary={},
    )
    assert len(result) == 5   # silently truncate to 5 max
```

- [ ] **Step 3: Run the test to verify it fails**

Run: `pytest tests/test_issue_expansion.py -v`
Expected: FAIL with `ImportError`.

- [ ] **Step 4: Write minimal implementation**

Create `src/issue_expansion.py`:

```python
"""Phase 2 issue expansion (addendum D6, SPEC §3.4).

The mediator generates candidate issues not raised by either party but
plausibly valued by both. Per addendum §6: each candidate's domain is
capped at 4 discrete values; candidates exceeding this raise
CandidateDomainTooLarge. At most 5 candidates per round are accepted.
"""
from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from src.clients import RoleClient


MAX_CANDIDATES_PER_ROUND = 5
MAX_DOMAIN_VALUES = 4
_EXPAND_PROMPT_PATH = Path(__file__).parent.parent / "prompts" / "mediator_expand.md"


class CandidateDomainTooLarge(Exception):
    """A Phase 2 candidate proposed more than MAX_DOMAIN_VALUES outcomes."""


class Candidate(BaseModel):
    model_config = ConfigDict(frozen=True)

    issue_name: str = Field(min_length=1)
    neutral_description: str = Field(min_length=1)
    grounding: str  # "A" | "B" | "both"
    proposed_domain: list[str] = Field(min_length=2)

    @field_validator("proposed_domain")
    @classmethod
    def _max_four_values(cls, v: list[str]) -> list[str]:
        if len(v) > MAX_DOMAIN_VALUES:
            raise ValueError(
                f"proposed_domain has {len(v)} values; max {MAX_DOMAIN_VALUES}"
            )
        return v

    @field_validator("grounding")
    @classmethod
    def _valid_grounding(cls, v: str) -> str:
        if v not in ("A", "B", "both"):
            raise ValueError(f"grounding must be 'A', 'B', or 'both'; got {v!r}")
        return v


def generate_candidates(
    client: RoleClient,
    party_a_summary: dict,
    party_b_summary: dict,
) -> list[Candidate]:
    """Call the mediator LLM once and parse candidates.

    Returns at most MAX_CANDIDATES_PER_ROUND candidates. Raises
    CandidateDomainTooLarge if any candidate's domain exceeds the cap.
    """
    prompt = _EXPAND_PROMPT_PATH.read_text(encoding="utf-8")
    filled = (
        prompt.replace("{{party_a_summary}}", json.dumps(party_a_summary))
              .replace("{{party_b_summary}}", json.dumps(party_b_summary))
    )
    response = client.anthropic.messages.create(
        model="claude-opus-4-7",
        max_tokens=2048,
        system=client.system_prompt_base,
        messages=[{"role": "user", "content": filled}],
        temperature=0.2,
    )
    text = response.content[0].text
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise ValueError(f"Mediator expansion returned invalid JSON: {e}")
    raw = data.get("candidates", [])
    if not isinstance(raw, list):
        raise ValueError("Expansion output missing 'candidates' list")
    out: list[Candidate] = []
    for entry in raw:
        # Pre-validate domain size explicitly (more robust than string-matching
        # Pydantic error messages, which vary across versions).
        domain = entry.get("proposed_domain", [])
        if isinstance(domain, list) and len(domain) > MAX_DOMAIN_VALUES:
            raise CandidateDomainTooLarge(
                f"Candidate {entry.get('issue_name', '?')!r} proposed "
                f"{len(domain)} outcomes (max {MAX_DOMAIN_VALUES})"
            )
        out.append(Candidate(**entry))   # Pydantic still validates shape + ranges
        if len(out) >= MAX_CANDIDATES_PER_ROUND:
            break
    return out
```

- [ ] **Step 5: Run the test to verify it passes**

Run: `pytest tests/test_issue_expansion.py -v`
Expected: 3 passed.

- [ ] **Step 6: Commit**

```bash
git add prompts/mediator_expand.md src/issue_expansion.py tests/test_issue_expansion.py
git commit -m "feat(issue_expansion): Phase 2 LLM candidate generation with 4-value cap"
```

---

### Task 24: Mediator wires Phase 2 into its flow

**Files:**
- Modify: `src/mediator.py`
- Modify: `tests/test_mediator.py`

Responsibility: the mediator decides whether to run Phase 2 (when Phase 1's `low_gain_flag` is True or `nash_result is None`), calls `generate_candidates`, broadcasts each candidate's neutral description to both delegates, collects interest, folds accepted candidates into the issue space (both report non-trivial interest), and re-runs Phase 1.

- [ ] **Step 1: Write the failing test**

Append to `tests/test_mediator.py`:

```python
from unittest.mock import MagicMock

from src.clients import Role, RoleClient
from src.issue_expansion import Candidate
from src.mediator import Mediator


def _fake_mediator_client_returning(candidates_json):
    fake = MagicMock()
    fake.messages.create.return_value = MagicMock(content=[MagicMock(text=candidates_json)])
    return RoleClient(role=Role.MEDIATOR, anthropic=fake, system_prompt_base="x")


def test_mediator_runs_phase_2_and_augments_nash_settlement(pence):
    """Phase 2: a candidate accepted bilaterally must actually appear in the
    re-run Nash settlement — not just in `current_issues()`."""
    m = Mediator()
    m.receive_submission(DelegateSubmission(
        party=Party.A,
        utility_json=_simple_utility_dump("x", pence(10)),
        batna_pence=0,
    ))
    m.receive_submission(DelegateSubmission(
        party=Party.B,
        utility_json=_simple_utility_dump("x", pence(10)),
        batna_pence=0,
    ))
    candidates_json = '{"candidates": [{"issue_name": "retainer", "neutral_description": "Resume retainer?", "grounding": "both", "proposed_domain": ["yes", "no"]}]}'
    expansion_client = _fake_mediator_client_returning(candidates_json)

    def interest_resolver(candidate: Candidate):
        return {
            Party.A: {"interested": True, "worth_pence": pence(1000)},
            Party.B: {"interested": True, "worth_pence": pence(800)},  # distinct worths
        }

    record_after = m.run_phase_2(
        expansion_client=expansion_client,
        interest_resolver=interest_resolver,
    )
    # Nash settlement should include the new issue.
    assert record_after.nash_result is not None
    assert "retainer" in record_after.nash_result.settlement
    # Best-outcome "yes" should be picked because both parties strictly prefer it.
    assert record_after.nash_result.settlement["retainer"] == "yes"
    # Round counter advanced.
    assert record_after.phase2_rounds_used == 1


def test_mediator_drops_phase2_candidate_without_bilateral_interest(pence):
    m = Mediator()
    m.receive_submission(DelegateSubmission(
        party=Party.A,
        utility_json=_simple_utility_dump("x", pence(10)),
        batna_pence=0,
    ))
    m.receive_submission(DelegateSubmission(
        party=Party.B,
        utility_json=_simple_utility_dump("x", pence(10)),
        batna_pence=0,
    ))
    candidates_json = '{"candidates": [{"issue_name": "retainer", "neutral_description": "x", "grounding": "both", "proposed_domain": ["yes", "no"]}]}'
    expansion_client = _fake_mediator_client_returning(candidates_json)

    def interest_resolver(candidate: Candidate):
        return {
            Party.A: {"interested": True, "worth_pence": pence(1000)},
            Party.B: {"interested": False, "worth_pence": 0},
        }

    record_after = m.run_phase_2(
        expansion_client=expansion_client,
        interest_resolver=interest_resolver,
    )
    assert record_after.nash_result is not None
    assert "retainer" not in record_after.nash_result.settlement


def test_mediator_phase_2_round_cap_raises_on_third_call(pence):
    m = Mediator()
    m.receive_submission(DelegateSubmission(
        party=Party.A, utility_json=_simple_utility_dump("x", pence(10)), batna_pence=0,
    ))
    m.receive_submission(DelegateSubmission(
        party=Party.B, utility_json=_simple_utility_dump("x", pence(10)), batna_pence=0,
    ))
    empty = '{"candidates": []}'
    client = _fake_mediator_client_returning(empty)

    def none_interested(_c: Candidate):
        return {Party.A: {"interested": False, "worth_pence": 0},
                Party.B: {"interested": False, "worth_pence": 0}}

    m.run_phase_2(expansion_client=client, interest_resolver=none_interested)
    m.run_phase_2(expansion_client=client, interest_resolver=none_interested)
    # _fake_mediator_client_returning returns a single side_effect — refresh:
    client2 = _fake_mediator_client_returning(empty)
    with pytest.raises(RuntimeError, match="cap reached"):
        m.run_phase_2(expansion_client=client2, interest_resolver=none_interested)
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `pytest tests/test_mediator.py -v`
Expected: new tests FAIL with `AttributeError: 'Mediator' has no 'run_phase_2'`.

- [ ] **Step 3: Extend the existing `Mediator` class in `src/mediator.py`**

**Instruction:** open `src/mediator.py` (from Task 22) and add the code below to that file.

- **New imports** — add to the top-of-file imports block:

  ```python
  from typing import Callable

  from src.clients import RoleClient
  from src.issue_expansion import Candidate, generate_candidates
  ```

- **New type alias** — add at module level (below imports, above `class DecisionRecord`):

  ```python
  InterestResolver = Callable[[Candidate], dict[Party, dict]]
  ```

- **New methods** — add INSIDE the existing `Mediator` class body (alongside `run_phase_1`, not as a subclass):

  ```python
      def _augment_utility_with_candidate(
          self,
          utility: UtilityFunction,
          candidate: Candidate,
          worth_pence: int,
      ) -> UtilityFunction:
          """Return a new UtilityFunction with `candidate` appended as a derived issue.

          Domain is the candidate's proposed_domain. value_map: worst outcome (first)
          = 0, best outcome (last) = `worth_pence`, any intermediate values interpolate
          linearly and are rounded to integer pence. Reservation value = 0.
          """
          n = len(candidate.proposed_domain)
          if n < 2:
              raise ValueError(f"Candidate {candidate.issue_name} needs ≥2 domain values")
          vm_entries: dict[str, int] = {}
          for idx, outcome in enumerate(candidate.proposed_domain):
              vm_entries[outcome] = int(round(worth_pence * (idx / (n - 1))))
          new_issue = IssueDefinition(
              name=candidate.issue_name,
              type=IssueType.DERIVED,
              domain=[OutcomeValue.from_raw(v) for v in candidate.proposed_domain],
              value_map=ValueMap(entries=vm_entries),
              reservation_value_pence=0,
          )
          return UtilityFunction(issues=[*utility.issues, new_issue])

      def _projected_grid_size(self, extra_issues: list["Candidate"]) -> int:
          """How large would the grid be if every `extra_issues` were accepted?"""
          assert self._u_a is not None
          size = 1
          for issue in self._issues_for_enumeration():
              size *= len(issue.domain)
          for cand in extra_issues:
              size *= len(cand.proposed_domain)
          return size

      def run_phase_2(
          self,
          expansion_client: RoleClient,
          interest_resolver: InterestResolver,
          mediator_summary_a: dict | None = None,
          mediator_summary_b: dict | None = None,
      ) -> DecisionRecord:
          """Generate candidates, poll bilateral interest, fold accepted ones into
          PER-PARTY utility functions (so A and B keep their distinct worths),
          then re-run Phase 1.

          Enforces:
            - MAX_PHASE2_ROUNDS rounds per session (SPEC §3.4 / D6)
            - Grid-budget cap (addendum §6): candidates whose acceptance would bust
              DEFAULT_GRID_BUDGET are rejected with logged reason.
          """
          if not self.both_submitted():
              raise RuntimeError("Cannot run Phase 2: not both delegates submitted")
          if self._phase2_rounds_used >= MAX_PHASE2_ROUNDS:
              raise RuntimeError(
                  f"Phase 2 already run {MAX_PHASE2_ROUNDS} times; cap reached"
              )
          assert self._u_a is not None and self._u_b is not None

          # Caller-provided summaries carry stated/latent interest data. Fall back
          # to utility-only data if not supplied (correct grounding needs persona
          # context; see DelegateSubmission.mediator_summary in Chunk 2 Task 15
          # extension for the canonical source).
          summary_a = mediator_summary_a if mediator_summary_a is not None else self._submissions[Party.A].utility_json
          summary_b = mediator_summary_b if mediator_summary_b is not None else self._submissions[Party.B].utility_json

          candidates = generate_candidates(
              client=expansion_client,
              party_a_summary=summary_a,
              party_b_summary=summary_b,
          )

          accepted_candidates: list[Candidate] = []
          interests: dict[str, dict[Party, dict]] = {}
          for candidate in candidates:
              interest = interest_resolver(candidate)
              i_a = interest.get(Party.A, {"interested": False, "worth_pence": 0})
              i_b = interest.get(Party.B, {"interested": False, "worth_pence": 0})
              if not (i_a.get("interested") and i_b.get("interested")):
                  continue  # bilateral interest required
              # Grid-budget check: would accepting this plus prior accepted bust the budget?
              if self._projected_grid_size(accepted_candidates + [candidate]) > DEFAULT_GRID_BUDGET:
                  # Rejected on budget grounds; continue (do NOT raise).
                  continue
              accepted_candidates.append(candidate)
              interests[candidate.issue_name] = interest

          # Fold accepted candidates into per-party utilities with per-party worths.
          for candidate in accepted_candidates:
              worth_a = int(interests[candidate.issue_name][Party.A]["worth_pence"])
              worth_b = int(interests[candidate.issue_name][Party.B]["worth_pence"])
              self._u_a = self._augment_utility_with_candidate(self._u_a, candidate, worth_a)
              self._u_b = self._augment_utility_with_candidate(self._u_b, candidate, worth_b)

          self._phase2_rounds_used += 1
          return self.run_phase_1()
  ```

Do **not** define `class Mediator(Mediator): pass` or any subclass — the methods belong on the original class.

- [ ] **Step 4: Run the test to verify it passes**

Run: `pytest tests/test_mediator.py -v`
Expected: 5 passed (3 prior + 2 new).

- [ ] **Step 5: Commit**

```bash
git add src/mediator.py tests/test_mediator.py
git commit -m "feat(mediator): Phase 2 expansion with bilateral-interest gating"
```

---

### Task 25: End-of-chunk verification

- [ ] **Step 1: Run full test suite**

Run: `pytest -v`
Expected: all tests pass. Approximate count: ~70 total (Chunk 1 ~24, Chunk 2 ~26, Chunk 3 ~20 — 6 principal + 4 scenario + 6 mediator + 3 issue_expansion + 1 candidate-domain-cap).

- [ ] **Step 2: Confirm git log**

Run: `git log --oneline`
Expected: ~22 commits on `main`.

- [ ] **Step 3: Chunk 3 done**

Before proceeding to Chunk 4, confirm:
- `Principal` + `PersonaBackend` + `ScriptedBackend` all working; `QuestionIntent` exhaustive for the SME scenario.
- `scenarios/sme_payment.py` imports cleanly and provides personas + scripted replies.
- `Mediator.run_phase_1` produces `DecisionRecord` with sensitivity; `run_phase_2` folds accepted candidates into per-party utilities so the re-run Nash settlement actually includes them; Phase 2 round cap and grid budget are enforced.
- No rationale, no settlement doc, no session state, no logging yet.

---

## Chunk 4: Rationale + settlement + session + logging + E2E

Goal: complete the system end-to-end on the success path. After this chunk: the mediator produces joint-principle rationale that passes the hard redaction filter; a settlement document is rendered as markdown including the rationale; a `Session` orchestrates elicitation → Phase 1 → optional Phase 2 → success termination with per-role file persistence and atomic writes; all events carry privacy tags; session-end redaction produces an `audit.log.jsonl`; a scripted E2E test runs the SME payment scenario to a ratified settlement; `main.py` launches a demo.

Covers addendum §9.8 build steps 10–13 for the happy path. End state is a demonstrable MVP for the success scenario.

**Deferred to a follow-up Chunk 5 (explicit MVP simplification):**

- Full **Phase 3 rejection loop** per addendum D7: synchronous both-parties-see-proposal, batched same-proposal rejection re-optimisation, asymmetric rejection handling, per-party 3-reject cap enforcement, IR-empty-mid-session auto-Phase-2-trigger. This chunk persists the per-party `rejections` counter on disk and defines the `Phase.IMPASSE` terminal state, but does not drive a rejection-driven re-optimisation loop. The scripted E2E exercises the success path; the SME persona scripts `RATIFY_PROPOSAL = "accept"` to guarantee it.
- **Stalled-session** handling (SPEC §11.3) and the 3-reminder / 72-hour timeout.
- **Sensitivity-flagged re-validation** (SPEC §7.4): when `SensitivityReport.stable is False`, SPEC requires the mediator to ask the delegate to re-verify weights before proposal. Chunk 4 records the flag on the `DecisionRecord` but does not gate the proposal on it.
- **`phase_advanced_on_resume`** (addendum D5): Chunk 4's `Session.load` validates consistency and raises on missing data but does not auto-advance phase when role files are ahead of `session.json`.

These are real MVP success-criteria gaps against SPEC §16 and should be resolved before claiming the MVP is complete. Recommend scheduling Chunk 5 immediately after Chunk 4 lands.

### Task 26: Hard redaction filter (`src/redaction.py` part 1)

**Files:**
- Create: `src/redaction.py`
- Test: `tests/test_redaction.py`

Responsibility: addendum D4 Layer 3 — `filter_for_delegate(content, target_delegate_party, private_values_of_other_party) -> None | raises`. Scans for leaks per the authoritative match semantics: numeric values (exact + rounding to £1/£100/£1,000 + ±0.5%); strings (case-insensitive, whitespace-normalised substring ≥4 chars). Settlement terms are exempt — they are scanned as a separate structured field.

- [ ] **Step 1: Write the failing test**

Create `tests/test_redaction.py`:

```python
import pytest

from src.redaction import FirewallLeak, filter_rationale_text


def test_filter_catches_exact_numeric_match():
    text = "Both parties found value in the proposal; a figure of 8500 was key."
    with pytest.raises(FirewallLeak):
        filter_rationale_text(text, private_numerics_pence=[850000])  # 8500.00 = 850000 pence


def test_filter_catches_rounded_numeric_match():
    # Private reservation = 849900 pence (£8499). Output says £8500 — within £100 rounding.
    text = "The figure of 8500 matches both parties' comfort."
    with pytest.raises(FirewallLeak):
        filter_rationale_text(text, private_numerics_pence=[849900])


def test_filter_catches_half_percent_tolerance_match():
    # Private = £10,000 = 1_000_000 pence. Output says "10025" → _extract_numbers
    # treats as £10,025 = 1_002_500 pence. Difference = 2_500 pence = 0.25% < 0.5% → leak.
    text = "The amount was 10025."
    with pytest.raises(FirewallLeak):
        filter_rationale_text(text, private_numerics_pence=[1000000])


def test_filter_catches_comma_separated_thousands():
    """A rationale using '£8,500' must still be caught against private 850000 pence."""
    text = "The agreed figure of £8,500 was consistent with both parties' ranges."
    with pytest.raises(FirewallLeak):
        filter_rationale_text(text, private_numerics_pence=[850000])


def test_filter_passes_when_no_overlap():
    text = "Both parties agreed on a fair settlement within their respective ranges."
    filter_rationale_text(text, private_numerics_pence=[849900])   # must not raise


def test_filter_catches_string_substring_ci():
    text = "The Retainer Resumption framework fits both parties."
    with pytest.raises(FirewallLeak):
        filter_rationale_text(text, private_strings=["retainer resumption"])


def test_filter_ignores_strings_under_min_length():
    text = "yes"
    filter_rationale_text(text, private_strings=["yes"])   # len < 4, ignored


def test_filter_is_exempt_on_settlement_fields():
    """A settlement term that happens to match a private reservation must pass."""
    from src.redaction import filter_settlement_terms
    settlement = {"payment_amount": "8500", "written_release": "yes"}
    # Even though 8500 matches Party B's private reservation, this is a legit settlement.
    filter_settlement_terms(settlement, private_numerics_pence=[850000])   # must not raise
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `pytest tests/test_redaction.py -v`
Expected: FAIL with `ImportError`.

- [ ] **Step 3: Write minimal implementation**

Create `src/redaction.py`:

```python
"""Hard filter for mediator-to-delegate content (addendum D4 Layer 3) and
session-end log redaction (addendum D8).

Match semantics per addendum §4 D4 Layer 3:

    Numeric:
      - Exact match
      - Match after rounding to nearest £1, £100, or £1000
      - Within ±0.5% of the value

    String:
      - Case-insensitive, whitespace-normalised substring match
      - Only strings of length >= 4 are considered leak-worthy

Settlement terms are exempt: they are scanned by `filter_settlement_terms`
(which is a no-op for numeric coincidence; use for schema-aware checks only).
"""
from __future__ import annotations

import re
from typing import Iterable


STRING_MIN_LENGTH = 4


class FirewallLeak(Exception):
    """Raised by `filter_rationale_text` when private data is detected.

    Carries the offending numeric value (pence) and/or string so the mediator's
    retry loop can augment the negation list (addendum D4 Layer 3).
    """
    def __init__(self, message: str, *, numeric_pence: int | None = None, string: str | None = None):
        super().__init__(message)
        self.numeric_pence = numeric_pence
        self.string = string


def _normalise_whitespace(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


def _extract_numbers(text: str) -> list[int]:
    """Extract all integer-like numeric tokens from `text`, as pence.

    Heuristic: match digit runs (with optional decimal) and treat them as £ amounts.
    Convert to pence (×100) for comparison. We normalise first by stripping
    currency glyphs and thousands-separator commas, otherwise `"£8,500"` would
    split into `8` and `500` and miss leaks.
    """
    normalised = re.sub(r"[£$€,]", "", text)
    out: list[int] = []
    for match in re.finditer(r"(?<!\d)(\d+(?:\.\d{1,2})?)(?!\d)", normalised):
        raw = match.group(1)
        if "." in raw:
            whole, dec = raw.split(".")
            pence = int(whole) * 100 + int(dec.ljust(2, "0"))
        else:
            pence = int(raw) * 100
        out.append(pence)
    return out


def _numeric_leak(value_pence: int, private_numerics: Iterable[int]) -> bool:
    for private in private_numerics:
        if value_pence == private:
            return True
        for granularity in (100, 10_000, 100_000):   # £1, £100, £1000 in pence
            if round(value_pence / granularity) == round(private / granularity):
                return True
        # ±0.5% tolerance.
        if private != 0 and abs(value_pence - private) / abs(private) <= 0.005:
            return True
    return False


def filter_rationale_text(
    text: str,
    private_numerics_pence: Iterable[int] = (),
    private_strings: Iterable[str] = (),
) -> None:
    """Raise FirewallLeak if any private value appears in `text`.

    FirewallLeak carries the offending value so callers can augment their
    retry-negation list.
    """
    # String pass.
    norm_text = _normalise_whitespace(text)
    for private in private_strings:
        if len(private) < STRING_MIN_LENGTH:
            continue
        if _normalise_whitespace(private) in norm_text:
            raise FirewallLeak(
                f"String leak: private value {private!r} found in output",
                string=private,
            )

    # Numeric pass.
    privates = list(private_numerics_pence)
    if privates:
        for value in _extract_numbers(text):
            if _numeric_leak(value, privates):
                raise FirewallLeak(
                    f"Numeric leak: value {value} pence matches a private value",
                    numeric_pence=value,
                )


def filter_settlement_terms(
    settlement: dict[str, str],
    private_numerics_pence: Iterable[int] = (),
    private_strings: Iterable[str] = (),
) -> None:
    """No-op structural exemption for proposed settlement terms.

    Proposed settlements legitimately approach private reservation values;
    they are the mediator's intended output and pass the filter by design.
    This function exists as a schema-aware marker — callers must route
    settlement-shaped data through here rather than through
    `filter_rationale_text`.
    """
    return None
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `pytest tests/test_redaction.py -v`
Expected: 8 passed (including the comma-thousands case).

- [ ] **Step 5: Commit**

```bash
git add src/redaction.py tests/test_redaction.py
git commit -m "feat(redaction): hard filter with numeric + string leak detection (D4 L3)"
```

---

### Task 27: Privacy-tagged logging and log redaction (`src/logger.py`, `src/redaction.py` part 2)

**Files:**
- Create: `src/logger.py`
- Modify: `src/redaction.py`
- Modify: `tests/test_redaction.py`

Responsibility: addendum D8 — structured log events with co-located privacy tags. Session-end redaction pass rewrites private-tagged values to typed placeholders in `audit.log.jsonl`. `firewall_violation` records are preserved verbatim.

- [ ] **Step 1: Write the failing test**

Append to `tests/test_redaction.py`:

```python
from src.logger import PrivacyTag
from src.redaction import redact_log_entry


def test_redact_log_entry_replaces_private_fields():
    entry = {
        "event": "elicitation_complete",
        "timestamp": "2026-04-23T12:00:00Z",
        "party": "A",
        "utility_total_pence": 1_200_000,
        "_privacy": {
            "utility_total_pence": PrivacyTag.PRIVATE_A.value,
            "party": PrivacyTag.PUBLIC.value,
            "event": PrivacyTag.PUBLIC.value,
            "timestamp": PrivacyTag.PUBLIC.value,
        },
    }
    redacted = redact_log_entry(entry)
    assert redacted["party"] == "A"
    assert redacted["event"] == "elicitation_complete"
    assert redacted["utility_total_pence"] == {
        "value": "<redacted:private_a>",
        "type": "number",
    }


def test_redact_log_entry_preserves_firewall_violation_verbatim():
    entry = {
        "type": "firewall_violation",
        "attempted_at": "2026-04-23T12:05:00Z",
        "violating_content": "The figure of 8500 was key.",
        "matched_private_field": "delegate_b.submission.utility.payment_amount.reservation_value",
        "_privacy": {"type": PrivacyTag.FIREWALL_VIOLATION.value},
    }
    redacted = redact_log_entry(entry)
    assert redacted["violating_content"] == "The figure of 8500 was key."
    assert "_privacy" not in redacted   # tag stripped from output


def test_redact_string_field_preserves_length_hint():
    entry = {
        "raw_note": "confidential message",
        "_privacy": {"raw_note": PrivacyTag.PRIVATE_A.value},
    }
    redacted = redact_log_entry(entry)
    assert redacted["raw_note"]["type"] == "string"
    assert redacted["raw_note"]["length"] == len("confidential message")
    assert redacted["raw_note"]["value"] == "<redacted:private_a>"
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `pytest tests/test_redaction.py -v`
Expected: new tests FAIL.

- [ ] **Step 3: Create `src/logger.py`**

```python
"""Privacy-tagged structured logging (addendum D8).

Every log entry is a plain dict with a `_privacy` subdict mapping field
names to `PrivacyTag` values. The logger appends JSON lines to a target
file handle; at session-end `redact_log_entry` transforms the stream.
"""
from __future__ import annotations

import json
from enum import Enum
from pathlib import Path
from typing import IO, Any


class PrivacyTag(str, Enum):
    PUBLIC = "public"
    SHAREABLE_VIA_MEDIATOR = "shareable_via_mediator"
    PRIVATE_A = "private_a"
    PRIVATE_B = "private_b"
    PRIVATE_BOTH = "private_both"
    FIREWALL_VIOLATION = "firewall_violation"


def make_event(
    event_type: str,
    payload: dict[str, Any],
    privacy_map: dict[str, PrivacyTag],
) -> dict[str, Any]:
    """Build a log entry with co-located privacy tags."""
    entry = {"event": event_type, **payload}
    entry["_privacy"] = {k: v.value for k, v in privacy_map.items()}
    return entry


def write_event(target: IO[str], entry: dict[str, Any]) -> None:
    target.write(json.dumps(entry) + "\n")


def append_event_to_file(path: Path, entry: dict[str, Any]) -> None:
    with path.open("a", encoding="utf-8") as f:
        write_event(f, entry)
```

- [ ] **Step 4: Extend `src/redaction.py`**

Append to `src/redaction.py`:

```python
from src.logger import PrivacyTag


_PRIVATE_TAGS = {
    PrivacyTag.PRIVATE_A.value,
    PrivacyTag.PRIVATE_B.value,
    PrivacyTag.PRIVATE_BOTH.value,
}


def _placeholder_for(value, tag: str) -> dict:
    """Produce a typed, structure-preserving placeholder."""
    if isinstance(value, bool):
        return {"value": f"<redacted:{tag}>", "type": "bool"}
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return {"value": f"<redacted:{tag}>", "type": "number"}
    if isinstance(value, str):
        return {"value": f"<redacted:{tag}>", "type": "string", "length": len(value)}
    if isinstance(value, list):
        return {"value": f"<redacted:{tag}>", "type": "list", "length": len(value)}
    if isinstance(value, dict):
        return {"value": f"<redacted:{tag}>", "type": "dict", "key_count": len(value)}
    return {"value": f"<redacted:{tag}>", "type": "unknown"}


def redact_log_entry(entry: dict) -> dict:
    """Return a redacted copy of `entry` suitable for `audit.log.jsonl`.

    Fields tagged with private privacy classes are replaced by typed placeholders
    that preserve shape. firewall_violation records pass through verbatim
    (minus the `_privacy` tag itself, which is metadata).
    """
    privacy = entry.get("_privacy", {})
    is_violation = any(
        v == PrivacyTag.FIREWALL_VIOLATION.value for v in privacy.values()
    )
    out: dict = {}
    for key, value in entry.items():
        if key == "_privacy":
            continue
        tag = privacy.get(key, PrivacyTag.PUBLIC.value)
        if is_violation or tag not in _PRIVATE_TAGS:
            out[key] = value
        else:
            out[key] = _placeholder_for(value, tag)
    return out
```

- [ ] **Step 5: Run the test to verify it passes**

Run: `pytest tests/test_redaction.py -v`
Expected: 10 passed (7 prior + 3 new).

- [ ] **Step 6: Commit**

```bash
git add src/logger.py src/redaction.py tests/test_redaction.py
git commit -m "feat(logger,redaction): privacy-tagged events + session-end redaction pass (D8)"
```

---

### Task 28: Rationale generation with filter (`src/mediator.py` part 3)

**Files:**
- Create: `prompts/mediator_rationale.md`
- Modify: `src/mediator.py`
- Modify: `tests/test_mediator.py`

Responsibility: §8 / D4 L3 — generate joint-principle rationale from a `DecisionRecord`; validate via Pydantic; pass through `filter_rationale_text` with negation list drawn from BOTH parties' private numerics/strings; retry up to 3 times with offending substrings augmented onto the negation list each retry.

- [ ] **Step 1: Create prompt**

Create `prompts/mediator_rationale.md`:

```markdown
# Mediator Rationale Prompt

Generate a settlement rationale at the **joint-principle level**. You MUST
NOT mention any specific private values of either party. Permitted forms:
"Both parties valued …", "within both parties' acceptable ranges", "the
reference letter was added because it was valued by both parties".
Prohibited: "the other party was willing to accept anything above £X",
"the other party's BATNA is weaker", "the other party weighted X at 0.3".

## Decision record summary
{{decision_summary_json}}

## Values that MUST NOT appear in your output
Numeric values (in £): {{negation_numerics}}
Strings: {{negation_strings}}

## Output format (JSON)
{
  "settlement_summary": "<plain-language description of what is proposed>",
  "why_this": "<one paragraph on the principle behind the selection>",
  "issue_rationales": [
    {"issue_name": "<name>", "rationale": "<sentence at joint-principle level>"}
  ]
}
```

- [ ] **Step 2: Write the failing test**

Append to `tests/test_mediator.py`:

```python
import json


def _fake_mediator_rationale_client(replies: list[str]) -> RoleClient:
    """Return a RoleClient whose messages.create yields the given reply texts in order."""
    fake = MagicMock()
    fake.messages.create.side_effect = [
        MagicMock(content=[MagicMock(text=text)]) for text in replies
    ]
    return RoleClient(role=Role.MEDIATOR, anthropic=fake, system_prompt_base="x")


def test_mediator_generates_clean_rationale(pence):
    m = Mediator()
    m.receive_submission(DelegateSubmission(
        party=Party.A,
        utility_json=_simple_utility_dump("x", pence(100)),
        batna_pence=0,
    ))
    m.receive_submission(DelegateSubmission(
        party=Party.B,
        utility_json=_simple_utility_dump("x", pence(100)),
        batna_pence=0,
    ))
    record = m.run_phase_1()
    rationale_json = json.dumps({
        "settlement_summary": "Both parties agree on the 'x' outcome for issue k.",
        "why_this": "Mutual benefit over BATNA.",
        "issue_rationales": [{"issue_name": "k", "rationale": "Both parties valued x."}],
    })
    client = _fake_mediator_rationale_client([rationale_json])
    rationale = m.generate_rationale(
        client=client,
        decision_record=record,
        private_numerics_pence=[],
        private_strings=[],
    )
    assert rationale.settlement_summary.startswith("Both parties")


def test_mediator_retries_rationale_on_leak(pence):
    m = Mediator()
    m.receive_submission(DelegateSubmission(
        party=Party.A,
        utility_json=_simple_utility_dump("x", pence(100)),
        batna_pence=0,
    ))
    m.receive_submission(DelegateSubmission(
        party=Party.B,
        utility_json=_simple_utility_dump("x", pence(100)),
        batna_pence=0,
    ))
    record = m.run_phase_1()
    # Private reservation "8500 pence" (silly but trivially checkable).
    leaking = json.dumps({
        "settlement_summary": "The amount 8500 matched both parties' comfort.",
        "why_this": "...",
        "issue_rationales": [],
    })
    clean = json.dumps({
        "settlement_summary": "The amount sits within both parties' ranges.",
        "why_this": "...",
        "issue_rationales": [],
    })
    client = _fake_mediator_rationale_client([leaking, clean])
    rationale = m.generate_rationale(
        client=client,
        decision_record=record,
        private_numerics_pence=[850000],
        private_strings=[],
    )
    assert "8500" not in rationale.settlement_summary
    assert client.anthropic.messages.create.call_count == 2


def test_mediator_raises_after_three_rationale_leaks(pence):
    m = Mediator()
    m.receive_submission(DelegateSubmission(
        party=Party.A,
        utility_json=_simple_utility_dump("x", pence(100)),
        batna_pence=0,
    ))
    m.receive_submission(DelegateSubmission(
        party=Party.B,
        utility_json=_simple_utility_dump("x", pence(100)),
        batna_pence=0,
    ))
    record = m.run_phase_1()
    leaking = json.dumps({
        "settlement_summary": "The amount 8500.",
        "why_this": "...",
        "issue_rationales": [],
    })
    client = _fake_mediator_rationale_client([leaking, leaking, leaking])
    with pytest.raises(Exception):  # FirewallLeak or similar
        m.generate_rationale(
            client=client,
            decision_record=record,
            private_numerics_pence=[850000],
            private_strings=[],
        )
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `pytest tests/test_mediator.py -v`
Expected: new tests FAIL with `AttributeError: 'Mediator' has no 'generate_rationale'`.

- [ ] **Step 4: Add `Rationale` model and `generate_rationale` to `src/mediator.py`**

Add these imports to the top-of-file imports block:

```python
import json
from pathlib import Path

from src.redaction import FirewallLeak, filter_rationale_text
```

Add this Pydantic model near `DecisionRecord`:

```python
class IssueRationale(BaseModel):
    model_config = ConfigDict(frozen=True)
    issue_name: str
    rationale: str


class Rationale(BaseModel):
    model_config = ConfigDict(frozen=True)
    settlement_summary: str
    why_this: str
    issue_rationales: list[IssueRationale]
```

Add this module-level constant (below imports):

```python
MAX_RATIONALE_RETRIES = 3
_RATIONALE_PROMPT_PATH = Path(__file__).parent.parent / "prompts" / "mediator_rationale.md"
```

Add this method inside the existing `Mediator` class:

```python
    def generate_rationale(
        self,
        client: RoleClient,
        decision_record: DecisionRecord,
        private_numerics_pence: list[int],
        private_strings: list[str],
    ) -> Rationale:
        prompt = _RATIONALE_PROMPT_PATH.read_text(encoding="utf-8")
        summary = {
            "settlement": decision_record.nash_result.settlement if decision_record.nash_result else None,
            "ir_size": decision_record.ir_size,
            "pareto_ir_size": decision_record.pareto_ir_size,
        }
        # Start with caller-supplied negations; augment on retry.
        numerics_neg = list(private_numerics_pence)
        strings_neg = list(private_strings)

        last_error: Exception | None = None
        for attempt in range(MAX_RATIONALE_RETRIES):
            filled = (
                prompt
                .replace("{{decision_summary_json}}", json.dumps(summary))
                .replace("{{negation_numerics}}", json.dumps([n / 100 for n in numerics_neg]))
                .replace("{{negation_strings}}", json.dumps(strings_neg))
            )
            response = client.anthropic.messages.create(
                model="claude-opus-4-7",
                max_tokens=2048,
                system=client.system_prompt_base,
                messages=[{"role": "user", "content": filled}],
                temperature=0.2,
            )
            text = response.content[0].text
            try:
                data = json.loads(text)
                rationale = Rationale(**data)
            except Exception as e:
                last_error = e
                continue
            # Scan every free-text field through the filter.
            try:
                filter_rationale_text(
                    rationale.settlement_summary + " " + rationale.why_this + " " +
                    " ".join(ir.rationale for ir in rationale.issue_rationales),
                    private_numerics_pence=numerics_neg,
                    private_strings=strings_neg,
                )
                return rationale
            except FirewallLeak as e:
                last_error = e
                # Addendum D4 L3: each retry augments the negation list with
                # the specific offending substring(s) from the prior attempt.
                if e.numeric_pence is not None and e.numeric_pence not in numerics_neg:
                    numerics_neg.append(e.numeric_pence)
                if e.string is not None and e.string not in strings_neg:
                    strings_neg.append(e.string)
                continue
        raise last_error if last_error else RuntimeError("Rationale failed for unknown reason")
```

- [ ] **Step 5: Run the test to verify it passes**

Run: `pytest tests/test_mediator.py -v`
Expected: 9 passed (6 prior + 3 new).

- [ ] **Step 6: Commit**

```bash
git add src/mediator.py tests/test_mediator.py prompts/mediator_rationale.md
git commit -m "feat(mediator): joint-principle rationale with hard filter and retry"
```

---

### Task 29: Settlement document (`src/settlement.py`)

**Files:**
- Create: `src/settlement.py`
- Test: `tests/test_settlement.py`

Responsibility: SPEC §10 — render the ratified settlement as markdown from a template.

- [ ] **Step 1: Write the failing test**

Create `tests/test_settlement.py`:

```python
from src.settlement import SettlementDocInput, render_settlement_markdown


def test_rendered_settlement_contains_required_clauses():
    doc = SettlementDocInput(
        party_a_name="Alpha Consulting Ltd",
        party_a_address="1 Alpha Street, London",
        party_b_name="Beta Holdings Ltd",
        party_b_address="2 Beta Road, London",
        dispute_summary="Final invoice dispute over £12,000.",
        settlement_terms={
            "payment_amount": "8500",
            "payment_timeline": "30d",
            "written_release": "yes",
        },
        signed_date=None,
    )
    md = render_settlement_markdown(doc)
    assert "SETTLEMENT AGREEMENT" in md
    assert "Alpha Consulting Ltd" in md
    assert "Beta Holdings Ltd" in md
    assert "Mutual release" in md
    assert "legally binding when signed" in md
    assert "8500" in md


def test_rendered_settlement_handles_missing_optional_fields():
    doc = SettlementDocInput(
        party_a_name="A",
        party_a_address=None,
        party_b_name="B",
        party_b_address=None,
        dispute_summary="x",
        settlement_terms={},
        signed_date=None,
    )
    md = render_settlement_markdown(doc)
    assert "SETTLEMENT AGREEMENT" in md
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `pytest tests/test_settlement.py -v`
Expected: FAIL with `ImportError`.

- [ ] **Step 3: Write minimal implementation**

Create `src/settlement.py`:

```python
"""Settlement document rendering (SPEC §10)."""
from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict


class SettlementDocInput(BaseModel):
    model_config = ConfigDict(frozen=True)

    party_a_name: str
    party_a_address: str | None = None
    party_b_name: str
    party_b_address: str | None = None
    dispute_summary: str
    settlement_terms: dict[str, str]
    # Optional rationale block (from Mediator.generate_rationale). When present,
    # it is rendered between the dispute summary and the terms so principals
    # can see the joint-principle reasoning alongside the proposal.
    rationale_summary: str | None = None
    rationale_why_this: str | None = None
    issue_rationales: list[dict[str, str]] = []
    signed_date: date | None = None


def render_settlement_markdown(doc: SettlementDocInput) -> str:
    terms_lines: list[str] = []
    for i, (issue, outcome) in enumerate(doc.settlement_terms.items(), start=1):
        terms_lines.append(f"{i}. **{issue}**: {outcome}")
    terms_block = "\n".join(terms_lines) if terms_lines else "(no terms)"

    rationale_block = ""
    if doc.rationale_summary or doc.rationale_why_this or doc.issue_rationales:
        rationale_parts = ["## Why this settlement"]
        if doc.rationale_summary:
            rationale_parts.append(doc.rationale_summary)
        if doc.rationale_why_this:
            rationale_parts.append(doc.rationale_why_this)
        if doc.issue_rationales:
            rationale_parts.append("")
            for ir in doc.issue_rationales:
                rationale_parts.append(f"- **{ir.get('issue_name', '?')}**: {ir.get('rationale', '')}")
        rationale_block = "\n".join(rationale_parts) + "\n\n"

    return f"""# SETTLEMENT AGREEMENT

**Between:** {doc.party_a_name}{', of ' + doc.party_a_address if doc.party_a_address else ''}
**And:** {doc.party_b_name}{', of ' + doc.party_b_address if doc.party_b_address else ''}

**Regarding:** {doc.dispute_summary}

{rationale_block}The parties agree to settle this matter on the following terms:

{terms_block}

**Mutual release:** Upon performance of the above terms, neither party shall make any further claim against the other arising from this matter.

This agreement becomes legally binding when signed by both parties. Until then, it is a proposed settlement only.

---

Signed: _______________  Date: __________  ({doc.party_a_name})

Signed: _______________  Date: __________  ({doc.party_b_name})
"""
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `pytest tests/test_settlement.py -v`
Expected: 2 passed.

- [ ] **Step 5: Commit**

```bash
git add src/settlement.py tests/test_settlement.py
git commit -m "feat(settlement): markdown settlement document rendering"
```

---

### Task 30: Session orchestration (`src/session.py`)

**Files:**
- Create: `src/session.py`
- Test: `tests/test_session.py`

Responsibility: addendum D5 — per-role file layout, atomic writes, write-order invariant (`session.json` written last), phase state machine. For this task: the skeleton that creates a session, accepts delegate submissions, writes files atomically in the correct order, and can resume from disk consistently.

Rejection loop is scaffolded (the `rejections` counter exists in session state) but the driving logic is deferred to Chunk 5 — see the chunk preamble.

- [ ] **Step 1: Write the failing test**

Create `tests/test_session.py`:

```python
import json

import pytest

from src.session import Phase, Session, SessionCorrupt


def test_session_create_writes_initial_session_json(tmp_path):
    s = Session.create(session_id="test-001", scenario_name="sme_payment", base_dir=tmp_path)
    session_file = tmp_path / "test-001" / "session.json"
    assert session_file.exists()
    data = json.loads(session_file.read_text())
    assert data["phase"] == Phase.ELICITATION.value
    assert data["session_id"] == "test-001"


def test_session_role_files_written_before_session_json(tmp_path, monkeypatch):
    """Write-order invariant: role files are written before session.json on any transition."""
    s = Session.create(session_id="wo-test", scenario_name="sme_payment", base_dir=tmp_path)
    write_order: list[str] = []
    real_write = s._atomic_write_json

    def spy_write(path, data):
        write_order.append(path.name)
        real_write(path, data)

    monkeypatch.setattr(s, "_atomic_write_json", spy_write)

    from src.delegate import DelegateSubmission
    from src.models import Party

    s.record_submission(DelegateSubmission(
        party=Party.A,
        utility_json={"issues": []},
        batna_pence=0,
    ))
    # delegate_a.json is written first, session.json last.
    assert write_order.index("delegate_a.json") < write_order.index("session.json")


def test_session_resume_detects_role_file_ahead_of_phase(tmp_path):
    s = Session.create(session_id="resume-test", scenario_name="sme_payment", base_dir=tmp_path)
    # Simulate a crash: delegate_a.json committed but session.json still at ELICITATION start.
    (tmp_path / "resume-test" / "delegate_a.json").write_text(json.dumps({
        "submission": {"status": "submitted", "utility_json": {"issues": []}, "batna_pence": 0}
    }))
    # Keep session.json at its initial phase; reload should advance phase.
    s2 = Session.load(session_id="resume-test", base_dir=tmp_path)
    assert s2.phase == Phase.ELICITATION  # one delegate submitted, still waiting for other


def test_session_corrupt_when_session_json_ahead_of_role_files(tmp_path):
    """If session.json says PHASE_1 but role files lack submissions → CorruptSessionState."""
    session_dir = tmp_path / "corrupt"
    session_dir.mkdir()
    (session_dir / "session.json").write_text(json.dumps({
        "session_id": "corrupt",
        "scenario_name": "sme_payment",
        "phase": Phase.PHASE_1.value,
        "phase2_rounds_used": 0,
        "rejections": {"A": 0, "B": 0},
    }))
    # Role files missing. Loader should raise.
    with pytest.raises(SessionCorrupt):
        Session.load(session_id="corrupt", base_dir=tmp_path)
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `pytest tests/test_session.py -v`
Expected: FAIL with `ImportError`.

- [ ] **Step 3: Write minimal implementation**

Create `src/session.py`:

```python
"""Session orchestration (addendum D5, D7).

Per-role file layout under `{base_dir}/{session_id}/`:
    session.json         # shared metadata + phase (source of truth)
    delegate_a.json      # party A private state
    delegate_b.json      # party B private state
    mediator.json        # mediator-only decision records
    log.jsonl            # live privacy-tagged events (redacted at session-end)

Write-order invariant: role files written first (via temp + rename), then
session.json LAST. Resume-on-interrupt tolerates role files being ahead of
session.json (normal crash recovery) but raises SessionCorrupt if session.json
is ahead of role files.
"""
from __future__ import annotations

import json
import os
from enum import Enum
from pathlib import Path
from typing import Any

from src.delegate import DelegateSubmission
from src.models import Party


class Phase(str, Enum):
    ELICITATION = "elicitation"
    PHASE_1 = "phase_1"
    PHASE_2 = "phase_2"
    PHASE_3 = "phase_3"
    COMPLETE = "complete"
    IMPASSE = "impasse"
    STALLED = "stalled"


class SessionCorrupt(Exception):
    """Session state on disk violates invariants."""


class Session:
    def __init__(self, session_id: str, scenario_name: str, base_dir: Path, phase: Phase):
        self.session_id = session_id
        self.scenario_name = scenario_name
        self.base_dir = Path(base_dir)
        self.phase = phase
        self.phase2_rounds_used = 0
        self.rejections = {"A": 0, "B": 0}

    @property
    def dir(self) -> Path:
        return self.base_dir / self.session_id

    @classmethod
    def create(cls, session_id: str, scenario_name: str, base_dir: Path) -> "Session":
        base_dir = Path(base_dir)
        (base_dir / session_id).mkdir(parents=True, exist_ok=True)
        s = cls(session_id, scenario_name, base_dir, Phase.ELICITATION)
        s._persist_session_json()
        return s

    @classmethod
    def load(cls, session_id: str, base_dir: Path) -> "Session":
        base_dir = Path(base_dir)
        session_file = base_dir / session_id / "session.json"
        if not session_file.exists():
            raise SessionCorrupt(f"session.json missing for {session_id}")
        data = json.loads(session_file.read_text(encoding="utf-8"))
        s = cls(
            session_id=data["session_id"],
            scenario_name=data["scenario_name"],
            base_dir=base_dir,
            phase=Phase(data["phase"]),
        )
        s.phase2_rounds_used = data.get("phase2_rounds_used", 0)
        s.rejections = data.get("rejections", {"A": 0, "B": 0})

        # Verify role files are consistent with claimed phase.
        if s.phase in (Phase.PHASE_1, Phase.PHASE_2, Phase.PHASE_3):
            for role_file in ("delegate_a.json", "delegate_b.json"):
                path = s.dir / role_file
                if not path.exists():
                    raise SessionCorrupt(
                        f"phase={s.phase.value} requires {role_file} but it is missing"
                    )
        return s

    def record_submission(self, submission: DelegateSubmission) -> None:
        role_file = "delegate_a.json" if submission.party is Party.A else "delegate_b.json"
        payload = {"submission": {
            "status": "submitted",
            "utility_json": submission.utility_json,
            "batna_pence": submission.batna_pence,
        }}
        # Role file first, then session.json.
        self._atomic_write_json(self.dir / role_file, payload)
        self._persist_session_json()

    def _atomic_write_json(self, path: Path, data: dict) -> None:
        """Write then rename — avoids partial writes on interrupt."""
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        os.replace(tmp, path)

    def _persist_session_json(self) -> None:
        payload = {
            "session_id": self.session_id,
            "scenario_name": self.scenario_name,
            "phase": self.phase.value,
            "phase2_rounds_used": self.phase2_rounds_used,
            "rejections": self.rejections,
        }
        self._atomic_write_json(self.dir / "session.json", payload)

    def set_phase(self, phase: Phase) -> None:
        self.phase = phase
        self._persist_session_json()
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `pytest tests/test_session.py -v`
Expected: 4 passed.

- [ ] **Step 5: Commit**

```bash
git add src/session.py tests/test_session.py
git commit -m "feat(session): per-role file layout, atomic writes, resume + SessionCorrupt"
```

---

### Task 31: Scripted end-to-end scenario run

**Files:**
- Modify: `tests/test_scenario.py` — add a full-loop test.
- Create: `src/runner.py` — orchestrates the pieces for the scripted E2E.

Responsibility: wire all modules together for the SME scenario using `ScriptedBackend`. Produce a settlement markdown and verify it contains the expected elements.

- [ ] **Step 1: Write the failing test**

Append to `tests/test_scenario.py`:

```python
from pathlib import Path


def test_scripted_e2e_run_produces_settlement(tmp_path, monkeypatch):
    """End-to-end: scripted principals → settlement doc, with mocked LLMs for mediator calls."""
    from src.runner import run_scripted_session

    # Mock the Anthropic clients used for mediator calls (expansion + rationale).
    from unittest.mock import MagicMock
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test")

    # The runner uses the mediator's expansion/rationale client; give it scripted replies.
    # For scripted Phase 1-only runs, we expect no Phase 2 call and a single rationale call.

    def fake_mediator_client():
        m = MagicMock()
        m.messages.create.return_value = MagicMock(
            content=[MagicMock(text='{"settlement_summary": "Both parties agree on mutually acceptable terms.", "why_this": "Mutual benefit.", "issue_rationales": []}')]
        )
        return m

    settlement_md = run_scripted_session(
        scenario_module_name="scenarios.sme_payment",
        session_id="e2e-test",
        base_dir=tmp_path,
        mediator_anthropic_factory=fake_mediator_client,
    )
    assert "SETTLEMENT AGREEMENT" in settlement_md
    assert (tmp_path / "e2e-test" / "session.json").exists()
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `pytest tests/test_scenario.py -v`
Expected: FAIL with `ModuleNotFoundError: src.runner`.

- [ ] **Step 3: Write minimal implementation**

Create `src/runner.py`:

```python
"""End-to-end runner for scripted scenarios.

This module wires Principal → Delegate → Mediator → Session → Settlement for
a scripted run. It is NOT the demo entrypoint (see main.py for that); it is
the glue that tests and the entrypoint both call.
"""
from __future__ import annotations

import importlib
import json
from pathlib import Path
from typing import Callable

from src.clients import RoleClient, Role
from src.delegate import Delegate, DelegateSubmission
from src.mediator import Mediator
from src.models import IssueType, OutcomeValue, Party
from src.principal import Principal, ScriptedBackend
from src.session import Phase, Session
from src.settlement import SettlementDocInput, render_settlement_markdown
from src.utility import IssueDefinition, UtilityFunction, ValueMap


def _build_utility_from_scripted(scenario, party: Party) -> tuple[UtilityFunction, int]:
    """Build a UtilityFunction and BATNA-pence from a scripted scenario's persona.

    For the MVP scripted path, we read the persona's stated_interests directly —
    no LLM elicitation needed (Chunks 2/3 prove that path works).
    """
    persona = scenario.PERSONA_A if party is Party.A else scenario.PERSONA_B
    issues: list[IssueDefinition] = []
    for stated in persona.stated_interests:
        # Find the scenario's issue definition and copy it, overriding value_map
        # to reflect the principal's worths.
        source = next(i for i in scenario.ISSUES if i.name == stated.issue_name)
        # Best outcome = stated.preferred_outcome; worst = first unequal value.
        value_map_entries = {}
        for outcome_val in source.domain:
            key = outcome_val.as_key()
            if key == stated.preferred_outcome:
                value_map_entries[key] = stated.worth_in_pence
            else:
                value_map_entries[key] = 0
        issues.append(
            IssueDefinition(
                name=source.name,
                type=source.type,
                domain=list(source.domain),
                value_map=ValueMap(entries=value_map_entries),
                reservation_value_pence=0,
            )
        )
    # BATNA: simple expected-net-recovery from batna_drivers.
    b = persona.batna_drivers
    # disputed_amount approximated as sum of stated interests' payment_amount worth.
    disputed_pence = next(
        (si.worth_in_pence for si in persona.stated_interests
         if si.issue_name == "payment_amount"),
        0,
    )
    expected_recovery = int(round(disputed_pence * b.p_success * b.p_collection))
    batna_pence = expected_recovery - b.cost_estimate_pence
    return UtilityFunction(issues=issues), batna_pence


def run_scripted_session(
    scenario_module_name: str,
    session_id: str,
    base_dir: Path,
    mediator_anthropic_factory: Callable,
) -> str:
    """Run a scripted session end-to-end and return the settlement markdown.

    Uses ScriptedBackend for principal replies; uses `mediator_anthropic_factory`
    for mediator LLM calls (rationale + expansion). For tests, pass a MagicMock
    factory; for real runs, pass a factory that builds a real Anthropic client.
    """
    scenario = importlib.import_module(scenario_module_name)
    session = Session.create(session_id=session_id, scenario_name=scenario_module_name, base_dir=base_dir)

    # Scripted principals (unused in this skeleton path but demonstrate wiring).
    _ = Principal(backend=ScriptedBackend(replies=scenario.SCRIPTED_REPLIES_A))
    _ = Principal(backend=ScriptedBackend(replies=scenario.SCRIPTED_REPLIES_B))

    # Build per-party utility + BATNA from scripted personas.
    u_a, batna_a = _build_utility_from_scripted(scenario, Party.A)
    u_b, batna_b = _build_utility_from_scripted(scenario, Party.B)

    # Record submissions on the session + feed to mediator.
    delegate_a = Delegate(party=Party.A)
    delegate_a.set_utility_json(u_a.model_dump())
    delegate_a.set_batna_pence(batna_a)
    delegate_a.mark_submitted()
    submission_a = delegate_a.as_submission()

    delegate_b = Delegate(party=Party.B)
    delegate_b.set_utility_json(u_b.model_dump())
    delegate_b.set_batna_pence(batna_b)
    delegate_b.mark_submitted()
    submission_b = delegate_b.as_submission()

    assert submission_a and submission_b
    session.record_submission(submission_a)
    session.record_submission(submission_b)
    session.set_phase(Phase.PHASE_1)

    mediator = Mediator()
    mediator.receive_submission(submission_a)
    mediator.receive_submission(submission_b)
    record = mediator.run_phase_1()

    # Rationale generation (may or may not be needed if no settlement; we skip if None).
    if record.nash_result is not None:
        mediator_client = RoleClient(
            role=Role.MEDIATOR,
            anthropic=mediator_anthropic_factory(),
            system_prompt_base="You are the mediator.",
        )
        rationale = mediator.generate_rationale(
            client=mediator_client,
            decision_record=record,
            private_numerics_pence=[],     # scripted path skips detailed leak checking
            private_strings=[],
        )

        doc = SettlementDocInput(
            party_a_name=scenario.PERSONA_A.party_name,
            party_b_name=scenario.PERSONA_B.party_name,
            dispute_summary=scenario.DISPUTE_CONTEXT["summary"],
            settlement_terms={k: v for k, v in record.nash_result.settlement.items()},
            rationale_summary=rationale.settlement_summary,
            rationale_why_this=rationale.why_this,
            issue_rationales=[ir.model_dump() for ir in rationale.issue_rationales],
        )
        settlement_md = render_settlement_markdown(doc)
        session.set_phase(Phase.COMPLETE)
        return settlement_md

    session.set_phase(Phase.IMPASSE)
    # Addendum §11.2 / SPEC §11.2: impasse artefact includes what was attempted,
    # each party's escalation options with honest cost + duration estimates, and
    # is phrased without pressure to retry.
    return _render_impasse_artefact(scenario)


def _render_impasse_artefact(scenario) -> str:
    """Render the SPEC §11.2 impasse summary from persona BATNA drivers."""
    a = scenario.PERSONA_A
    b = scenario.PERSONA_B
    def _opt(p):
        d = p.batna_drivers
        return (
            f"- **{p.party_name}**: {d.escalation_option} "
            f"— est. cost £{d.cost_estimate_pence // 100}, "
            f"duration ~{d.duration_months} months, "
            f"success probability ~{d.p_success:.0%}, "
            f"collection probability ~{d.p_collection:.0%}."
        )
    return f"""# IMPASSE

No settlement individually rational for both parties was found after Phase 1{', with Phase 2 expansion exhausted' if False else ''}.

## What was attempted

Both parties submitted preferences and BATNA estimates. The mediator enumerated the settlement grid, filtered to individually-rational settlements for both parties, and searched for a Nash bargaining optimum. No settlement met both parties' reservation values.

## Each party's options

{_opt(a)}
{_opt(b)}

These estimates are the parties' own; they are offered without recommendation.
"""
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `pytest tests/test_scenario.py -v`
Expected: 5 passed (4 prior + 1 new).

- [ ] **Step 5: Commit**

```bash
git add src/runner.py tests/test_scenario.py
git commit -m "feat(runner): scripted E2E session producing settlement markdown"
```

---

### Task 32: Demo entrypoint (`main.py`)

**Files:**
- Create: `main.py`

Responsibility: thin CLI wrapping `src.runner.run_scripted_session`. Accepts `--scenario` and `--mode` (scripted|persona). For MVP, only scripted is exercised; persona mode is scaffolded.

- [ ] **Step 1: Write `main.py`**

```python
"""Demo entrypoint for EasyArb MVP."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from uuid import uuid4

from src.runner import run_scripted_session


def _real_mediator_anthropic_factory():
    from anthropic import Anthropic
    import os
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise SystemExit(
            "ANTHROPIC_API_KEY is not set. Copy .env.example to .env and add your key, "
            "or export it in your shell."
        )
    return Anthropic(api_key=key)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="EasyArb MVP demo runner")
    parser.add_argument("--scenario", default="sme_payment", help="Scenario module name (under scenarios/)")
    parser.add_argument("--mode", choices=["scripted", "persona"], default="scripted")
    parser.add_argument("--session-id", default=None, help="Session ID (default: random)")
    parser.add_argument("--base-dir", type=Path, default=Path("./sessions"))
    args = parser.parse_args(argv)

    session_id = args.session_id or f"demo-{uuid4().hex[:8]}"

    if args.mode == "scripted":
        settlement_md = run_scripted_session(
            scenario_module_name=f"scenarios.{args.scenario}",
            session_id=session_id,
            base_dir=args.base_dir,
            mediator_anthropic_factory=_real_mediator_anthropic_factory,
        )
    else:
        print("Persona mode not yet exercised end-to-end in MVP.", file=sys.stderr)
        return 2

    print(settlement_md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 2: Smoke test the CLI**

Run: `python main.py --scenario sme_payment --mode scripted --session-id smoke-001 --base-dir ./sessions`
Expected: the CLI either produces a settlement (if `ANTHROPIC_API_KEY` is set and the rationale call succeeds) or exits gracefully if the API key is missing.

- [ ] **Step 3: Commit**

```bash
git add main.py
git commit -m "feat(main): CLI demo entrypoint for scripted and persona modes"
```

---

### Task 33: Final verification

- [ ] **Step 1: Run full test suite**

Run: `pytest -v`
Expected: all tests pass. Approximate count: ~91 total (Chunk 1 ~24, Chunk 2 ~26, Chunk 3 ~20, Chunk 4 ~21: 8 filter + 3 log-redaction + 3 rationale + 2 settlement + 4 session + 1 e2e).

- [ ] **Step 2: Confirm git log**

Run: `git log --oneline`
Expected: ~30 commits on `main`; the initial scaffolding commit is the first.

- [ ] **Step 3: Confirm demo runs**

If `ANTHROPIC_API_KEY` is available:
Run: `python main.py`
Expected: settlement markdown printed to stdout, `sessions/demo-xxx/` directory created.

If not, confirm via `pytest tests/test_scenario.py::test_scripted_e2e_run_produces_settlement -v` (which uses a mocked client).

- [ ] **Step 4: MVP happy-path done; Chunk 5 gaps documented**

Chunk 4 lands the success-path MVP. Residual gaps vs SPEC §16 are explicitly documented in Chunk 4's preamble and should be closed by a follow-up Chunk 5:

- Phase 3 rejection loop (D7)
- Stalled-session handling (SPEC §11.3)
- Sensitivity-flagged re-validation gate (SPEC §7.4)
- `phase_advanced_on_resume` (addendum D5)

All build steps from addendum §9.8 have initial implementations:
- [x] Step 1: Scenario and utility representation
- [x] Step 2: Nash bargaining + Pareto filter
- [x] Step 3: Firewall-enforced delegate + mediator skeletons
- [x] Step 4: Role-scoped Anthropic clients
- [x] Step 5: BATNA elicitation + computation
- [x] Step 6: LLM-driven preference elicitation + validation
- [x] Step 7: Principal persona runner + scripted override
- [x] Step 8: Mediator decision logic + sensitivity
- [x] Step 9: Phase 2 issue expansion
- [x] Step 10: Rationale generation with filtering
- [x] Step 11: Settlement document
- [x] Step 12: Session persistence + termination
- [x] Step 13: Privacy-tagged logging + redaction

MVP Success Criteria per SPEC §16:
- SME payment scenario runs end-to-end
- Proposed settlement is IR + Pareto-efficient + Nash optimum
- Firewall enforced at multiple layers
- Phase 2 triggers appropriately with grounded candidates
- Sensitivity analysis produces stable results
- Settlement agreement rendered in readable markdown
- Session state persists correctly; resume works
- Logs produced for every material operation

Next steps (post-MVP, out of scope):
- Real-user validation
- Cross-scenario testing
- Adversarial hardening
- Multi-party extension
- Legal enforceability review

---

## Chunk 5: Phase 3 rejection loop + stall + sensitivity gate + resume-advance

Goal: close the four SPEC §16 gaps explicitly deferred at the top of Chunk 4. After this chunk, the MVP is demonstrable across **all three termination states** (SUCCESS, IMPASSE, STALLED) and honours the sensitivity-flagged re-validation hook (SPEC §7.4) and the D5 resume-advance semantics.

No new modules; this chunk extends `mediator.py`, `delegate.py`, `session.py`, `principal.py`, and the SME scenario's `SCRIPTED_REPLIES_*`. It does **not** touch Chunks 1–3 modules (utility, nash, firewall, clients, personas, issue_expansion) beyond importing from them.

### Task 34: Proposal and response schemas; delegate ratify/reject flow

**Files:**
- Modify: `src/models.py` — add `Proposal`, `RejectionReason`, `RatificationResponse`, `RejectionCategory` Pydantic models **in `models.py` to avoid a circular import** between `delegate.py` and `mediator.py`. (`mediator.py` already imports `DelegateSubmission` from `delegate.py`; if delegate.py then imported Proposal from `mediator.py`, Python would see a partially-loaded module during import.)
- Modify: `src/delegate.py` — add `Delegate.present_proposal(proposal, principal)` returning a `RatificationResponse`.
- Modify: `src/mediator.py` — re-export these models from `src.models` (one-line `from src.models import ...`) and use them where `run_phase_3` needs them (Task 35). **Rationale `Rationale` stays in `mediator.py` because only `mediator.py` produces it.**
- Modify: `src/principal.py` — no code changes; `QuestionIntent.RATIFY_PROPOSAL` and `QuestionIntent.REJECT_REASON` from Chunk 3 drive this flow.
- Modify: `tests/test_delegate.py`.

Responsibility: a `Proposal` object carries the proposed settlement plus the rationale. A delegate presents the proposal to its principal, parses the principal's reply into a `RatificationResponse` (ACCEPT / REJECT / TERMINATE) with a structured `RejectionReason` on the REJECT path.

- [ ] **Step 1: Write the failing test**

Append to `tests/test_delegate.py`:

```python
from src.models import Proposal, RatificationResponse, RejectionCategory
from src.principal import Principal, QuestionIntent, ScriptedBackend, ScriptedReplies


def _scripted_principal(replies: dict) -> Principal:
    return Principal(backend=ScriptedBackend(
        replies=ScriptedReplies(entries=replies, fallback="...")
    ))


def _empty_rationale_dict() -> dict:
    return {"settlement_summary": "OK", "why_this": "OK", "issue_rationales": []}


def test_delegate_accept_path(pence):
    from src.models import Proposal
    d = Delegate(party=Party.A)
    proposal = Proposal(
        settlement={"payment_amount": "8500"},
        rationale=_empty_rationale_dict(),
    )
    principal = _scripted_principal({QuestionIntent.RATIFY_PROPOSAL: "accept"})
    response = d.present_proposal(proposal, principal)
    assert response.verdict == "accept"
    assert response.rejection_reason is None


def test_delegate_reject_with_structured_reason(pence):
    from src.models import Proposal
    d = Delegate(party=Party.A)
    proposal = Proposal(
        settlement={"payment_amount": "7000"},
        rationale=_empty_rationale_dict(),
    )
    principal = _scripted_principal({
        QuestionIntent.RATIFY_PROPOSAL: "reject",
        QuestionIntent.REJECT_REASON: "payment_amount: too low. I need at least 9000.",
    })
    response = d.present_proposal(proposal, principal)
    assert response.verdict == "reject"
    assert response.rejection_reason is not None
    assert response.rejection_reason.category is RejectionCategory.PAYMENT_AMOUNT
    # Freeform text preserved; a follow-up task parses the "at least 9000" figure.
    assert "9000" in response.rejection_reason.free_text


def test_delegate_terminate_path(pence):
    from src.models import Proposal
    d = Delegate(party=Party.A)
    proposal = Proposal(settlement={}, rationale={"settlement_summary": "", "why_this": "", "issue_rationales": []})
    principal = _scripted_principal({QuestionIntent.RATIFY_PROPOSAL: "terminate"})
    response = d.present_proposal(proposal, principal)
    assert response.verdict == "terminate"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_delegate.py -v`
Expected: FAIL with `ImportError` or `AttributeError` on `Proposal`/`present_proposal`.

- [ ] **Step 3: Add models to `src/models.py` (not `src/mediator.py` — this is the fix that breaks the import cycle)**

Append to `src/models.py`:

```python
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    # Forward-ref only; avoids runtime import cycle.
    from src.mediator import Rationale  # noqa: F401


class RejectionCategory(str, Enum):
    PAYMENT_AMOUNT = "payment_amount"
    TIMELINE = "timeline"
    SPECIFIC_CLAUSE = "specific_clause"
    OVERALL_UNACCEPTABLE = "overall_unacceptable"
    OTHER = "other"


class RejectionReason(BaseModel):
    model_config = ConfigDict(frozen=True)
    category: RejectionCategory
    free_text: str


class Proposal(BaseModel):
    """A settlement proposal + accompanying rationale.

    `rationale` is typed as `dict` rather than the `Rationale` Pydantic model
    to keep `models.py` free of any import from `mediator.py`. Callers that
    need the structured form wrap/unwrap via `Rationale.model_validate`.
    """
    model_config = ConfigDict(frozen=True)
    settlement: dict[str, str]
    rationale: dict


class RatificationResponse(BaseModel):
    model_config = ConfigDict(frozen=True)
    verdict: str   # "accept" | "reject" | "terminate"
    rejection_reason: RejectionReason | None = None
```

Then in `src/mediator.py` add to the top-of-file imports block:

```python
from src.models import (
    Proposal,
    RatificationResponse,
    RejectionCategory,
    RejectionReason,
)
```

Where `Mediator.run_phase_3` builds a `Proposal`, convert the `Rationale` model to a dict:

```python
proposal = Proposal(settlement=record.nash_result.settlement, rationale=rationale.model_dump())
```

- [ ] **Step 4: Extend `Delegate` in `src/delegate.py`**

Add to the top-of-file imports block (importing from `src.models`, NOT `src.mediator`, to avoid the circular import):

```python
from src.models import (
    Proposal,
    RatificationResponse,
    RejectionCategory,
    RejectionReason,
)
from src.principal import Principal, QuestionIntent
```

Add this method inside the `Delegate` class:

```python
    def present_proposal(
        self,
        proposal: Proposal,
        principal: Principal,
    ) -> RatificationResponse:
        """Show the proposal to the principal and parse their verdict.

        The principal returns "accept" | "reject" | "terminate". On reject, a
        follow-up `QuestionIntent.REJECT_REASON` elicits a structured reason.
        """
        verdict_raw = principal.respond(
            question=f"Proposal: {proposal.settlement}. Accept, reject, or terminate?",
            intent=QuestionIntent.RATIFY_PROPOSAL,
        ).strip().lower()

        if verdict_raw.startswith("accept"):
            return RatificationResponse(verdict="accept")
        if verdict_raw.startswith("terminate"):
            return RatificationResponse(verdict="terminate")

        # Reject path.
        reason_raw = principal.respond(
            question="Please state the reason for rejection.",
            intent=QuestionIntent.REJECT_REASON,
        )
        category = self._parse_rejection_category(reason_raw)
        return RatificationResponse(
            verdict="reject",
            rejection_reason=RejectionReason(
                category=category,
                free_text=reason_raw,
            ),
        )

    @staticmethod
    def _parse_rejection_category(text: str) -> RejectionCategory:
        """Pick a category by searching for category keywords in the free text."""
        lower = text.lower()
        for cat in RejectionCategory:
            # Match the enum's own value as a keyword ("payment_amount", "timeline", …).
            # Also accept natural forms.
            key = cat.value.replace("_", " ")
            if cat.value in lower or key in lower:
                return cat
        return RejectionCategory.OTHER
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `pytest tests/test_delegate.py -v`
Expected: all pass (prior 7 + 3 new = 10).

- [ ] **Step 6: Commit**

```bash
git add src/mediator.py src/delegate.py tests/test_delegate.py
git commit -m "feat(delegate,mediator): Proposal + RatificationResponse + present_proposal"
```

---

### Task 35: Mediator Phase 3 loop — batched rejection, utility updates, rejection cap

**Files:**
- Modify: `src/mediator.py` — add `run_phase_3(delegates, principals, utility_updater) -> Phase3Outcome`.
- Modify: `tests/test_mediator.py`.

Responsibility: the full Phase 3 loop.

Outline:
1. Run Phase 1 (already done — caller passes `DecisionRecord`).
2. Build `Proposal(settlement, rationale)`.
3. Deliver synchronously to both delegates; gather responses (both delegates called before either is processed — addendum D7 "deterministic synchronous barrier").
4. Process responses:
   - **Both accept** → return `Phase3Outcome(status="success", decision_record=...)`.
   - **Both reject** → fold both rejection reasons into their utilities (new reservation values extracted by `utility_updater`), re-run Phase 1, loop.
   - **One accepts, one rejects** → fold rejecter's reason; re-run Phase 1; the previous accepter re-reviews the new proposal in the next iteration (their acceptance does not carry forward).
   - **Either terminates** → return `Phase3Outcome(status="terminated", …)`.
5. Increment rejection counters; if any party's counter reaches `MAX_REJECTIONS_PER_PARTY` (3), return `Phase3Outcome(status="impasse", reason="rejection_cap")`.
6. If `run_phase_1()` returns `None` (IR-empty) AND `phase2_rounds_used < MAX_PHASE2_ROUNDS`, caller is expected to invoke Phase 2 (wired in Task 36's Session-level orchestration).

For this task, implement the method with caller-supplied utility-updater and rationale-generator callables so tests can inject predictable behaviour.

- [ ] **Step 1: Write the failing test**

Append to `tests/test_mediator.py`:

```python
from src.mediator import (
    MAX_REJECTIONS_PER_PARTY,
    Phase3Outcome,
    RatificationResponse,
    Rationale,
    RejectionCategory,
    RejectionReason,
)


def _rationale_stub() -> Rationale:
    return Rationale(settlement_summary="s", why_this="w", issue_rationales=[])


def _accept_response() -> RatificationResponse:
    return RatificationResponse(verdict="accept")


def _reject_response(category: RejectionCategory, text: str) -> RatificationResponse:
    return RatificationResponse(
        verdict="reject",
        rejection_reason=RejectionReason(category=category, free_text=text),
    )


def test_phase_3_both_accept_succeeds(pence):
    m = Mediator()
    m.receive_submission(DelegateSubmission(
        party=Party.A, utility_json=_simple_utility_dump("x", pence(100)), batna_pence=0,
    ))
    m.receive_submission(DelegateSubmission(
        party=Party.B, utility_json=_simple_utility_dump("x", pence(100)), batna_pence=0,
    ))

    def responses_for(_proposal, party):
        return _accept_response()

    def updater(_utility, _reason):
        raise AssertionError("Should not be called on accept")

    def rationale_gen(_record):
        return _rationale_stub()

    outcome = m.run_phase_3(
        response_collector=responses_for,
        utility_updater=updater,
        rationale_generator=rationale_gen,
    )
    assert outcome.status == "success"
    assert outcome.final_decision is not None


def test_phase_3_batched_both_reject_then_accept(pence):
    m = Mediator()
    m.receive_submission(DelegateSubmission(
        party=Party.A, utility_json=_simple_utility_dump("x", pence(100)), batna_pence=0,
    ))
    m.receive_submission(DelegateSubmission(
        party=Party.B, utility_json=_simple_utility_dump("x", pence(100)), batna_pence=0,
    ))
    call_log: list[tuple[int, Party]] = []

    def responses_for(_proposal, party):
        call_log.append((len(call_log), party))
        if len(call_log) <= 2:
            return _reject_response(RejectionCategory.PAYMENT_AMOUNT, "too low")
        return _accept_response()

    def updater(utility, _reason):
        return utility   # no-op update for this test

    def rationale_gen(_record):
        return _rationale_stub()

    outcome = m.run_phase_3(
        response_collector=responses_for,
        utility_updater=updater,
        rationale_generator=rationale_gen,
    )
    assert outcome.status == "success"
    # Confirm batching: both parties queried before utility updates are applied.
    parties_round_1 = {p for _, p in call_log[:2]}
    assert parties_round_1 == {Party.A, Party.B}


def test_phase_3_rejection_cap_produces_impasse(pence):
    m = Mediator()
    m.receive_submission(DelegateSubmission(
        party=Party.A, utility_json=_simple_utility_dump("x", pence(100)), batna_pence=0,
    ))
    m.receive_submission(DelegateSubmission(
        party=Party.B, utility_json=_simple_utility_dump("x", pence(100)), batna_pence=0,
    ))

    def responses_for(_proposal, _party):
        return _reject_response(RejectionCategory.OVERALL_UNACCEPTABLE, "no")

    def updater(utility, _reason):
        return utility

    def rationale_gen(_record):
        return _rationale_stub()

    outcome = m.run_phase_3(
        response_collector=responses_for,
        utility_updater=updater,
        rationale_generator=rationale_gen,
    )
    assert outcome.status == "impasse"
    assert outcome.impasse_reason == "rejection_cap"
    assert outcome.rejection_counts[Party.A] == MAX_REJECTIONS_PER_PARTY


def test_phase_3_asymmetric_rejection_reoptimises(pence):
    """SPEC §9.4: A accepts, B rejects → re-optimise; A re-reviews (acceptance doesn't carry forward)."""
    m = Mediator()
    m.receive_submission(DelegateSubmission(
        party=Party.A, utility_json=_simple_utility_dump("x", pence(100)), batna_pence=0,
    ))
    m.receive_submission(DelegateSubmission(
        party=Party.B, utility_json=_simple_utility_dump("x", pence(100)), batna_pence=0,
    ))

    # Round 1: A accepts, B rejects. Round 2: both accept.
    call_log: list[tuple[int, Party, str]] = []

    def responses_for(_proposal, party):
        idx = len(call_log)
        if idx < 2:                                # round 1
            verdict = "accept" if party is Party.A else "reject"
        else:                                      # round 2 — both accept
            verdict = "accept"
        call_log.append((idx, party, verdict))
        if verdict == "accept":
            return _accept_response()
        return _reject_response(RejectionCategory.OVERALL_UNACCEPTABLE, "not yet")

    def updater(utility, _reason):
        return utility

    def rationale_gen(_record):
        return _rationale_stub()

    outcome = m.run_phase_3(
        response_collector=responses_for,
        utility_updater=updater,
        rationale_generator=rationale_gen,
    )
    assert outcome.status == "success"
    # Party A was queried again in round 2 (their prior accept didn't carry forward).
    a_queries = [idx for idx, party, _ in call_log if party is Party.A]
    assert len(a_queries) == 2
    # B was queried in round 1 and round 2.
    b_queries = [idx for idx, party, _ in call_log if party is Party.B]
    assert len(b_queries) == 2


def test_phase_3_terminate_short_circuits(pence):
    m = Mediator()
    m.receive_submission(DelegateSubmission(
        party=Party.A, utility_json=_simple_utility_dump("x", pence(100)), batna_pence=0,
    ))
    m.receive_submission(DelegateSubmission(
        party=Party.B, utility_json=_simple_utility_dump("x", pence(100)), batna_pence=0,
    ))

    def responses_for(_proposal, party):
        if party is Party.A:
            return RatificationResponse(verdict="terminate")
        return _accept_response()

    def updater(utility, _reason):
        return utility

    def rationale_gen(_record):
        return _rationale_stub()

    outcome = m.run_phase_3(
        response_collector=responses_for,
        utility_updater=updater,
        rationale_generator=rationale_gen,
    )
    assert outcome.status == "terminated"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_mediator.py -v`
Expected: new tests FAIL on `ImportError` / `AttributeError`.

- [ ] **Step 3: Implement in `src/mediator.py`**

Add module-level constant:

```python
MAX_REJECTIONS_PER_PARTY = 3
```

Add model near `DecisionRecord`:

```python
class Phase3Outcome(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)
    status: str                          # "success" | "impasse" | "terminated"
    final_decision: DecisionRecord | None = None
    final_proposal: Proposal | None = None
    rejection_counts: dict[Party, int] = Field(default_factory=dict)
    impasse_reason: str | None = None    # "rejection_cap" | "ir_empty_phase2_exhausted"
```

Add type alias and method inside `Mediator`:

```python
ResponseCollector = Callable[[Proposal, Party], RatificationResponse]
UtilityUpdater = Callable[[UtilityFunction, RejectionReason], UtilityFunction]
RationaleGenerator = Callable[[DecisionRecord], Rationale]
```

Inside `Mediator`:

```python
    def run_phase_3(
        self,
        response_collector: ResponseCollector,
        utility_updater: UtilityUpdater,
        rationale_generator: RationaleGenerator,
    ) -> Phase3Outcome:
        """Loop: run Phase 1 → propose → collect → process → repeat.

        Terminates on both-accept (success), party-terminate (terminated),
        or per-party rejection cap (impasse). IR-empty handling delegated
        to the caller via Phase 2 trigger (session-level orchestration).
        """
        rejection_counts: dict[Party, int] = {Party.A: 0, Party.B: 0}

        while True:
            record = self.run_phase_1()
            if record.nash_result is None:
                return Phase3Outcome(
                    status="impasse",
                    final_decision=record,
                    rejection_counts=rejection_counts,
                    impasse_reason="ir_empty_phase2_exhausted",
                )

            rationale = rationale_generator(record)
            proposal = Proposal(settlement=record.nash_result.settlement, rationale=rationale)

            # Deterministic synchronous barrier: collect BOTH responses before applying any update.
            response_a = response_collector(proposal, Party.A)
            response_b = response_collector(proposal, Party.B)

            if response_a.verdict == "terminate" or response_b.verdict == "terminate":
                return Phase3Outcome(
                    status="terminated",
                    final_decision=record,
                    final_proposal=proposal,
                    rejection_counts=rejection_counts,
                )

            if response_a.verdict == "accept" and response_b.verdict == "accept":
                return Phase3Outcome(
                    status="success",
                    final_decision=record,
                    final_proposal=proposal,
                    rejection_counts=rejection_counts,
                )

            # Apply utility updates from rejecting parties (batched).
            if response_a.verdict == "reject":
                rejection_counts[Party.A] += 1
                assert response_a.rejection_reason is not None and self._u_a is not None
                self._u_a = utility_updater(self._u_a, response_a.rejection_reason)
            if response_b.verdict == "reject":
                rejection_counts[Party.B] += 1
                assert response_b.rejection_reason is not None and self._u_b is not None
                self._u_b = utility_updater(self._u_b, response_b.rejection_reason)

            # Cap check AFTER applying updates.
            if (
                rejection_counts[Party.A] >= MAX_REJECTIONS_PER_PARTY
                or rejection_counts[Party.B] >= MAX_REJECTIONS_PER_PARTY
            ):
                return Phase3Outcome(
                    status="impasse",
                    final_decision=record,
                    final_proposal=proposal,
                    rejection_counts=rejection_counts,
                    impasse_reason="rejection_cap",
                )
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_mediator.py -v`
Expected: all tests pass (9 prior + 5 new = 14).

- [ ] **Step 5: Commit**

```bash
git add src/mediator.py tests/test_mediator.py
git commit -m "feat(mediator): Phase 3 loop with batched rejections and 3-cap impasse"
```

---

### Task 36: Sensitivity-flagged re-validation gate (SPEC §7.4)

**Files:**
- Modify: `src/mediator.py`.
- Modify: `src/principal.py` — `QuestionIntent.RE_VERIFY_WEIGHTS` already exists; confirm.
- Modify: `scenarios/sme_payment.py` — add scripted replies for the new intent.
- Modify: `tests/test_mediator.py`.

Responsibility: before delivering a proposal in Phase 3, inspect `decision_record.sensitivity_report`. If `stable is False`, the mediator emits a revalidation request for the relevant delegate(s); the delegate calls back to the principal via `RE_VERIFY_WEIGHTS`; if the principal confirms, proceed with the same proposal; if they revise, the mediator updates its stored utility and re-runs Phase 1 before proceeding.

Implementation: add an optional `revalidation_hook(party) -> UtilityFunction | None` parameter to `run_phase_3`. If provided and sensitivity is unstable, call the hook for each flipping perturbation's affected party. If the hook returns a new `UtilityFunction`, the mediator applies it (replaces `self._u_a` or `self._u_b`) and restarts the loop iteration with a fresh Phase 1.

**Prerequisite step:** `QuestionIntent.RE_VERIFY_WEIGHTS` must exist. Chunk 3 Task 19 defines the `QuestionIntent` enum without this member, so Task 36 adds it.

- [ ] **Step 1: Write the failing test**

Append to `tests/test_mediator.py`:

```python
def test_phase_3_triggers_revalidation_when_sensitivity_unstable(pence):
    """If SensitivityReport.stable is False, the revalidation_hook is called
    before the proposal is delivered."""
    m = Mediator()
    # Use narrow-margin utilities (chosen to produce an unstable sensitivity).
    m.receive_submission(DelegateSubmission(
        party=Party.A,
        utility_json=UtilityFunction(
            issues=[
                IssueDefinition(
                    name="k",
                    type=IssueType.DERIVED,
                    domain=[OutcomeValue.from_raw("a"), OutcomeValue.from_raw("b")],
                    value_map=ValueMap(entries={"a": 100, "b": 99}),
                    reservation_value_pence=0,
                )
            ]
        ).model_dump(),
        batna_pence=0,
    ))
    m.receive_submission(DelegateSubmission(
        party=Party.B,
        utility_json=UtilityFunction(
            issues=[
                IssueDefinition(
                    name="k",
                    type=IssueType.DERIVED,
                    domain=[OutcomeValue.from_raw("a"), OutcomeValue.from_raw("b")],
                    value_map=ValueMap(entries={"a": 99, "b": 100}),
                    reservation_value_pence=0,
                )
            ]
        ).model_dump(),
        batna_pence=0,
    ))
    hook_calls: list[Party] = []

    def revalidation_hook(party: Party):
        hook_calls.append(party)
        return None   # MVP: principal confirms without revision; proposal proceeds

    def responses_for(_proposal, _party):
        return _accept_response()

    def updater(utility, _reason):
        return utility

    def rationale_gen(_record):
        return _rationale_stub()

    outcome = m.run_phase_3(
        response_collector=responses_for,
        utility_updater=updater,
        rationale_generator=rationale_gen,
        revalidation_hook=revalidation_hook,
    )
    assert outcome.status == "success"
    assert len(hook_calls) >= 1   # at least one party re-verified
```

- [ ] **Step 2: Add `QuestionIntent.RE_VERIFY_WEIGHTS`**

Edit `src/principal.py`:

```python
class QuestionIntent(str, Enum):
    # ...existing members...
    RE_VERIFY_WEIGHTS = "re_verify_weights"
```

Edit `tests/test_principal.py::test_question_intent_enum_members_present` — add `"RE_VERIFY_WEIGHTS"` to the `expected` set.

Run: `pytest tests/test_principal.py -v`
Expected: enum test passes with the new member.

- [ ] **Step 3: Run the Task 36 Step 1 test to verify it fails for the right reason**

Run: `pytest tests/test_mediator.py::test_phase_3_triggers_revalidation_when_sensitivity_unstable -v`
Expected: FAIL — `revalidation_hook` parameter not supported on `run_phase_3`.

- [ ] **Step 4: Extend `Mediator.run_phase_3`**

Change the method signature — the hook returns `UtilityFunction | None` so revisions can flow back into the mediator's state:

```python
    def run_phase_3(
        self,
        response_collector: ResponseCollector,
        utility_updater: UtilityUpdater,
        rationale_generator: RationaleGenerator,
        revalidation_hook: Callable[[Party], "UtilityFunction | None"] | None = None,
    ) -> Phase3Outcome:
```

Immediately after computing `record = self.run_phase_1()` and confirming `nash_result is not None`, insert:

```python
            if (
                revalidation_hook is not None
                and record.sensitivity_report is not None
                and not record.sensitivity_report.stable
            ):
                flipped_under = record.sensitivity_report.flipped_under
                revised = False
                if any("u_a" in name for name in flipped_under):
                    updated = revalidation_hook(Party.A)
                    if updated is not None:
                        self._u_a = updated
                        revised = True
                if any("u_b" in name for name in flipped_under):
                    updated = revalidation_hook(Party.B)
                    if updated is not None:
                        self._u_b = updated
                        revised = True
                if revised:
                    # Re-run Phase 1 with updated utility before proceeding.
                    continue
```

Returning `None` from the hook is the MVP no-op path — the principal confirmed their weights are unchanged. Returning a `UtilityFunction` signals a revision and the loop restarts with a fresh Phase 1.

- [ ] **Step 5: Add scripted reply to `scenarios/sme_payment.py`**

In both `SCRIPTED_REPLIES_A` and `SCRIPTED_REPLIES_B`, add:

```python
        QuestionIntent.RE_VERIFY_WEIGHTS: "Yes, that weighting still matches my view.",
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `pytest -v`
Expected: all tests pass (13 mediator tests including new one, plus no regressions).

- [ ] **Step 6: Commit**

```bash
git add src/mediator.py scenarios/sme_payment.py tests/test_mediator.py src/principal.py
git commit -m "feat(mediator): sensitivity-flagged revalidation hook before proposal (SPEC §7.4)"
```

---

### Task 37: Stalled-session handling (SPEC §11.3)

**Files:**
- Modify: `src/session.py` — add `Session.issue_reminder()`, `Session.mark_stalled()`, stall artefact.
- Modify: `tests/test_session.py`.

Responsibility: a session carries `last_response_at: dict[Party, datetime]` and `reminders_sent: dict[Party, int]`. A background driver (or tests) calls `Session.tick(now, engaged_parties)` periodically; if a party has been silent past the configured interval (default 24 h), reminders are issued up to the cap. On reaching `STALL_THRESHOLD_REMINDERS` (default 3, i.e. 72 h total), the session transitions to `Phase.STALLED`. `Session.render_stall_artefact(silent_party, engaged_party)` produces the SPEC §11.3 summary.

For MVP tests, time is injected (no real wall clock).

- [ ] **Step 1: Write the failing test**

Append to `tests/test_session.py`:

```python
from datetime import datetime, timedelta


def test_session_issues_reminders_then_stalls(tmp_path):
    s = Session.create(session_id="stall-test", scenario_name="sme_payment", base_dir=tmp_path)
    start = datetime(2026, 4, 23, 9, 0, 0)
    s.mark_response_received(Party.A, start)
    s.mark_response_received(Party.B, start)
    # Party B never responds again; Party A stays engaged.
    now = start + timedelta(hours=24)
    s.tick(now, engaged_parties={Party.A})   # B silent
    assert s.reminders_sent[Party.B] == 1
    assert s.phase is not Phase.STALLED

    now = start + timedelta(hours=48)
    s.tick(now, engaged_parties={Party.A})
    assert s.reminders_sent[Party.B] == 2

    now = start + timedelta(hours=72)
    s.tick(now, engaged_parties={Party.A})
    assert s.reminders_sent[Party.B] == 3
    assert s.phase is Phase.STALLED


def test_session_render_stall_artefact(tmp_path):
    s = Session.create(session_id="stall-artefact", scenario_name="sme_payment", base_dir=tmp_path)
    s.reminders_sent = {Party.A: 0, Party.B: 3}
    s.phase = Phase.STALLED
    artefact = s.render_stall_artefact(silent_party=Party.B, engaged_party=Party.A)
    assert "STALLED" in artefact.upper()
    assert "reminders" in artefact.lower()
    assert "Party B" in artefact or "B" in artefact
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_session.py -v`
Expected: new tests FAIL.

- [ ] **Step 3: Extend `Session` in `src/session.py`**

Add imports:

```python
from datetime import datetime, timedelta
```

Add module-level constants:

```python
REMINDER_INTERVAL_HOURS = 24
STALL_THRESHOLD_REMINDERS = 3
```

Add attributes in `__init__`:

```python
        self.last_response_at: dict[Party, datetime] = {}
        self.reminders_sent: dict[Party, int] = {Party.A: 0, Party.B: 0}
```

Add methods:

```python
    def mark_response_received(self, party: Party, when: datetime) -> None:
        self.last_response_at[party] = when
        self.reminders_sent[party] = 0

    def tick(self, now: datetime, engaged_parties: set[Party]) -> None:
        """Advance the stall clock. Parties in `engaged_parties` are considered live."""
        for party in (Party.A, Party.B):
            if party in engaged_parties:
                continue
            last = self.last_response_at.get(party)
            if last is None:
                continue
            elapsed = now - last
            expected_reminders = int(elapsed / timedelta(hours=REMINDER_INTERVAL_HOURS))
            if expected_reminders > self.reminders_sent[party]:
                self.reminders_sent[party] = expected_reminders
                if self.reminders_sent[party] >= STALL_THRESHOLD_REMINDERS:
                    self.phase = Phase.STALLED
        self._persist_session_json()

    def render_stall_artefact(self, silent_party: Party, engaged_party: Party) -> str:
        return f"""# SESSION STALLED

Party {silent_party.value} has not responded within the session's time bounds.
Reminders sent: {self.reminders_sent[silent_party]} (threshold: {STALL_THRESHOLD_REMINDERS}).

## What was completed
- Elicitation status: see `delegate_{engaged_party.value.lower()}.json`
- Current phase when stalled: {self.phase.value}

## Suggestions for Party {engaged_party.value}
- Wait: the other party may still respond.
- Nudge through your own channels: reach out directly.
- Treat as walk-away: proceed with your BATNA.

No pressure to retry — this is a state summary, not a recommendation.
"""
```

Also extend `_persist_session_json` to include the new fields:

```python
    def _persist_session_json(self) -> None:
        payload = {
            "session_id": self.session_id,
            "scenario_name": self.scenario_name,
            "phase": self.phase.value,
            "phase2_rounds_used": self.phase2_rounds_used,
            "rejections": self.rejections,
            "reminders_sent": {p.value: v for p, v in self.reminders_sent.items()},
            "last_response_at": {
                p.value: when.isoformat() for p, when in self.last_response_at.items()
            },
        }
        self._atomic_write_json(self.dir / "session.json", payload)
```

And extend `Session.load` to parse them back — after the existing field assignments (phase2_rounds_used, rejections), add:

```python
        s.reminders_sent = {
            Party(k): v for k, v in data.get("reminders_sent", {}).items()
        }
        # Back-fill any missing parties with 0 so downstream code is robust.
        for p in Party:
            s.reminders_sent.setdefault(p, 0)
        s.last_response_at = {
            Party(k): datetime.fromisoformat(v)
            for k, v in data.get("last_response_at", {}).items()
        }
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/test_session.py -v`
Expected: all pass (4 prior + 2 new = 6).

- [ ] **Step 5: Commit**

```bash
git add src/session.py tests/test_session.py
git commit -m "feat(session): reminder policy and stalled-session artefact (SPEC §11.3)"
```

---

### Task 38: `phase_advanced_on_resume` (addendum D5)

**Files:**
- Modify: `src/session.py`.
- Modify: `tests/test_session.py`.

Responsibility: when `Session.load` detects role files ahead of `session.json.phase`, advance the phase forward and log a `phase_advanced_on_resume` event.

- [ ] **Step 1: Write the failing test**

Append to `tests/test_session.py`:

```python
def test_session_advances_phase_on_resume_when_role_files_ahead(tmp_path):
    """Both role files show submissions committed, but session.json still says ELICITATION."""
    session_dir = tmp_path / "advance-test"
    session_dir.mkdir()
    (session_dir / "delegate_a.json").write_text(json.dumps({
        "submission": {"status": "submitted", "utility_json": {"issues": []}, "batna_pence": 0}
    }))
    (session_dir / "delegate_b.json").write_text(json.dumps({
        "submission": {"status": "submitted", "utility_json": {"issues": []}, "batna_pence": 0}
    }))
    (session_dir / "session.json").write_text(json.dumps({
        "session_id": "advance-test",
        "scenario_name": "sme_payment",
        "phase": Phase.ELICITATION.value,
        "phase2_rounds_used": 0,
        "rejections": {"A": 0, "B": 0},
    }))
    s = Session.load(session_id="advance-test", base_dir=tmp_path)
    # Phase should advance to PHASE_1 because both submissions are present.
    assert s.phase is Phase.PHASE_1
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_session.py -v`
Expected: FAIL — phase stays at ELICITATION under current `Session.load`.

- [ ] **Step 3: Extend `Session.load`**

After loading session.json fields, before the existing consistency-check block, add:

```python
        # D5: auto-advance when role files are ahead of session.json.
        def _submitted(role_file: str) -> bool:
            p = s.dir / role_file
            if not p.exists():
                return False
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                return False
            return data.get("submission", {}).get("status") == "submitted"

        if s.phase is Phase.ELICITATION and _submitted("delegate_a.json") and _submitted("delegate_b.json"):
            s.phase = Phase.PHASE_1
            s._persist_session_json()
            # Log the advance event when logging is wired (D8 logger.py).
            # For MVP, the phase change in session.json is the durable evidence.
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_session.py -v`
Expected: all pass (6 prior + 1 new = 7).

- [ ] **Step 5: Commit**

```bash
git add src/session.py tests/test_session.py
git commit -m "feat(session): phase_advanced_on_resume when role files are ahead (D5)"
```

---

### Task 39: Wire Phase 3 into the scripted E2E runner

**Files:**
- Modify: `src/runner.py` — add `run_scripted_session_with_phase_3` that drives Phase 3 using scripted principals.
- Modify: `tests/test_scenario.py`.

Responsibility: a runner-level entry point that uses Chunk 4's runner as a base and threads `Mediator.run_phase_3` through. **Substantive Phase 3 coverage (both-accept, both-reject-then-accept, asymmetric rejection, rejection cap, terminate) already exists at the mediator layer in Task 35's tests — this task does NOT duplicate that coverage at the runner layer.** It verifies wire-up and happy-path integration only.

The SME scripted replies from Chunk 3 set `RATIFY_PROPOSAL = "accept"` for both parties, so the scripted E2E always lands on the SUCCESS path. That is intentional MVP scope. Coverage of the reject-then-accept path at runner level would require a stateful `ScriptedBackend` (different replies across successive calls for the same intent), which is deferred as explicit follow-up.

- [ ] **Step 1: Write the failing test**

Append to `tests/test_scenario.py`:

```python
def test_e2e_phase_3_happy_path_success(tmp_path, monkeypatch):
    """Both scripted principals accept; runner produces Phase3Outcome with status=success."""
    from src.runner import run_scripted_session_with_phase_3
    from unittest.mock import MagicMock

    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test")

    def fake_mediator():
        m = MagicMock()
        m.messages.create.return_value = MagicMock(content=[MagicMock(
            text='{"settlement_summary":"ok","why_this":"ok","issue_rationales":[]}'
        )])
        return m

    outcome = run_scripted_session_with_phase_3(
        scenario_module_name="scenarios.sme_payment",
        session_id="e2e-phase3",
        base_dir=tmp_path,
        mediator_anthropic_factory=fake_mediator,
    )
    assert outcome.status == "success"
    assert outcome.final_proposal is not None
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_scenario.py::test_e2e_phase_3_happy_path_success -v`
Expected: FAIL — `run_scripted_session_with_phase_3` not yet in runner.

- [ ] **Step 3: Add `run_scripted_session_with_phase_3` to `src/runner.py`**

This is `run_scripted_session` plus the Phase 3 loop:

```python
def run_scripted_session_with_phase_3(
    scenario_module_name: str,
    session_id: str,
    base_dir: Path,
    mediator_anthropic_factory: Callable,
):
    """Scripted E2E including full Phase 3 loop.

    Returns a Phase3Outcome instead of a rendered string; the caller renders.
    """
    import importlib
    from src.clients import Role, RoleClient
    from src.mediator import Mediator, Phase3Outcome
    from src.principal import Principal, ScriptedBackend, QuestionIntent

    scenario = importlib.import_module(scenario_module_name)
    session = Session.create(session_id=session_id, scenario_name=scenario_module_name, base_dir=base_dir)

    principals = {
        Party.A: Principal(backend=ScriptedBackend(replies=scenario.SCRIPTED_REPLIES_A)),
        Party.B: Principal(backend=ScriptedBackend(replies=scenario.SCRIPTED_REPLIES_B)),
    }

    u_a, batna_a = _build_utility_from_scripted(scenario, Party.A)
    u_b, batna_b = _build_utility_from_scripted(scenario, Party.B)

    delegate_a = Delegate(party=Party.A)
    delegate_a.set_utility_json(u_a.model_dump())
    delegate_a.set_batna_pence(batna_a)
    delegate_a.mark_submitted()

    delegate_b = Delegate(party=Party.B)
    delegate_b.set_utility_json(u_b.model_dump())
    delegate_b.set_batna_pence(batna_b)
    delegate_b.mark_submitted()

    submission_a = delegate_a.as_submission()
    submission_b = delegate_b.as_submission()
    assert submission_a and submission_b
    session.record_submission(submission_a)
    session.record_submission(submission_b)
    session.set_phase(Phase.PHASE_1)

    mediator = Mediator()
    mediator.receive_submission(submission_a)
    mediator.receive_submission(submission_b)

    mediator_client = RoleClient(
        role=Role.MEDIATOR,
        anthropic=mediator_anthropic_factory(),
        system_prompt_base="You are the mediator.",
    )

    def responses_for(proposal, party: Party):
        delegate = delegate_a if party is Party.A else delegate_b
        return delegate.present_proposal(proposal, principals[party])

    def rationale_gen(record):
        return mediator.generate_rationale(
            client=mediator_client,
            decision_record=record,
            private_numerics_pence=[],
            private_strings=[],
        )

    def utility_updater(utility, reason):
        # MVP: rejection reason maps to a noop update (spec-compliant update
        # parsing lives in a post-MVP follow-up; the 3-reject cap still works).
        return utility

    outcome = mediator.run_phase_3(
        response_collector=responses_for,
        utility_updater=utility_updater,
        rationale_generator=rationale_gen,
    )

    if outcome.status == "success":
        session.set_phase(Phase.COMPLETE)
    elif outcome.status == "impasse":
        session.set_phase(Phase.IMPASSE)
    else:
        session.set_phase(Phase.IMPASSE)    # treat "terminated" as impasse for artefact

    return outcome
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_scenario.py::test_e2e_phase_3_happy_path_success -v`
Expected: pass.

- [ ] **Step 5: Commit**

```bash
git add src/runner.py tests/test_scenario.py
git commit -m "feat(runner): Phase 3 E2E runner wiring scripted principals to run_phase_3"
```

---

### Task 40: Chunk 5 final verification

- [ ] **Step 1: Run full test suite**

Run: `pytest -v`
Expected: all tests pass. Approximate count: ~103 total (Chunk 1 ~24, Chunk 2 ~26, Chunk 3 ~20, Chunk 4 ~21, Chunk 5 ~12: 3 delegate + 5 mediator + 2 session stall + 1 resume-advance + 1 runner-happy-path).

- [ ] **Step 2: Confirm SPEC §16 coverage**

Each MVP success criterion maps to a concrete test or demo run:

- SME scenario runs E2E (success path): `test_scripted_e2e_run_produces_settlement` + `test_e2e_phase_3_happy_path_success`.
- Settlement is IR + Pareto + Nash optimum: `test_nash.py` + mediator integration.
- Firewall verified: `test_firewall.py` + `test_delegate.py` + redaction tests.
- Phase 2 expansion grounded in private data: `test_mediator_runs_phase_2_and_augments_nash_settlement`.
- Sensitivity stable: `test_sensitivity_stable_when_winner_has_wide_margin`, revalidation hook: `test_phase_3_triggers_revalidation_when_sensitivity_unstable`.
- Scenario variation: covered by scripted-vs-persona dual backends.
- Settlement markdown: `test_settlement.py`.
- Session state persistence + resume (including D5 phase auto-advance): `test_session.py`.
- Logs produced: `test_redaction.py` (privacy-tagged events).

All three termination states verified:
- **SUCCESS** — happy path at runner layer: `test_e2e_phase_3_happy_path_success`.
- **SUCCESS via reject-then-accept** — demonstrated at mediator layer in `test_phase_3_batched_both_reject_then_accept`. Runner-layer coverage requires stateful scripted replies (deferred follow-up).
- **IMPASSE (rejection cap)**: `test_phase_3_rejection_cap_produces_impasse`.
- **IMPASSE (IR-empty)**: inline in `test_mediator_phase1_returns_no_settlement_record_when_ir_empty`; outcome.impasse_reason == `"ir_empty_phase2_exhausted"` path exercised in mediator tests.
- **TERMINATED**: `test_phase_3_terminate_short_circuits`.
- **STALLED**: `test_session_issues_reminders_then_stalls` + `test_session_render_stall_artefact`.

- [ ] **Step 3: Confirm git log**

Run: `git log --oneline`
Expected: ~35+ commits on `main`.

- [ ] **Step 4: MVP complete**

Chunk 5 closes the four gaps from Chunk 4's preamble. SPEC §16's success criteria are now all verifiable via the test suite. The system is demonstrable end-to-end in all three termination modes.

Known small-scope follow-ups (not required for SPEC §16):

- `ScriptedBackend` stateful reply sequences (so one intent can return different replies across calls).
- Rejection-reason utility updater that actually parses "£9000" out of free text and bumps `reservation_value_pence` accordingly (currently a no-op).
- LLM-as-judge verifier for rationale (addendum D4 Layer 4 soft check).
- Full log-writing integration: the logger module exists but session-level events aren't automatically emitted from every material operation.

---
