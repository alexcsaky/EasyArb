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
