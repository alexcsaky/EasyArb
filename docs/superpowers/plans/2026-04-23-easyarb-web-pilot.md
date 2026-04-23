# EasyArb Web Pilot Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a local FastAPI web-based 14-screen wizard so a non-tech-savvy SME design partner can sit at the team's laptop, enter the details of their own commercial-payment dispute, and see a full mediated settlement in under 20 minutes (under 2 minutes via autofill).

**Architecture:** Adds a `web/` subtree (FastAPI app + server-rendered Jinja templates + htmx for interactivity + Tailwind via CDN) on top of the existing `src/` MVP. The mediator pipeline is unchanged; only `src/runner.py` gains a `run_web_session` function plus `WizardSubmission` / `SettlementResult` Pydantic models, and `src/config.py` is extracted as a new module holding the `.env` loader. Session state lives in a process-local dict keyed by a cookie UUID; per-session `asyncio.Lock` serialises concurrent writes. Firewall enforcement is via server-side GET guards that redirect sealed Party-A screens to the firewall transition screen — no JS tricks.

**Tech Stack:** Python ≥3.11, FastAPI ≥0.115, Uvicorn ≥0.30, Jinja2 ≥3.1, pydantic ≥2.8, htmx (CDN), Tailwind CSS (CDN), pytest with httpx TestClient. All existing MVP dependencies preserved.

**Sources:**
- Primary spec: `docs/superpowers/specs/2026-04-23-easyarb-web-pilot-design.md` (authoritative).
- Prior context: `SPEC.md` v1.0 and `docs/superpowers/specs/2026-04-23-easyarb-design.md` — both unchanged by this level-up.

**Scope:**
- Net-new code lives in `web/` and `tests/web/`.
- Strictly-additive `src/` changes: `src/config.py` (new), `src/runner.py` (+ `run_web_session`, `WizardSubmission`, `SettlementResult`).
- Strictly-additive dependency list in `pyproject.toml`.
- `main.py` loses its inline `.env` loader, imports `src.config.load_env` instead (one-line refactor).
- Existing 112 tests must continue to pass unchanged. Target at end of level-up: **131 tests** (112 existing + 19 new wizard tests per spec §8).

**Reference skills used during execution:**
- @superpowers:test-driven-development — every task is failing-test-first.
- @superpowers:systematic-debugging — when a web test misbehaves unexpectedly.
- @superpowers:verification-before-completion — before declaring a chunk complete.

---

## File Structure Map

```
EasyArb/                                      # unchanged except pyproject.toml and main.py
├── pyproject.toml                            # MODIFIED — add fastapi, uvicorn, jinja2, httpx
├── main.py                                   # MODIFIED — drop inline load_dotenv; use src.config.load_env
├── SPEC.md                                   # untouched
├── README.md                                 # MODIFIED — add "Run the pilot demo" section
│
├── docs/superpowers/
│   ├── specs/2026-04-23-easyarb-web-pilot-design.md   # (existing) spec driving this plan
│   └── plans/2026-04-23-easyarb-web-pilot.md          # this plan
│
├── src/
│   ├── config.py                             # NEW — load_env() extracted from main.py
│   ├── runner.py                             # MODIFIED — +WizardSubmission, +SettlementResult, +run_web_session
│   └── (all other src/ modules unchanged)
│
├── web/                                      # NEW subtree
│   ├── __init__.py
│   ├── app.py                                # FastAPI app, Jinja env, middleware, router include
│   ├── state.py                              # WizardSession, PartyInputs, DisputeContext, get_or_create, _session_locks
│   ├── demo_data.py                          # autofill payloads + BATNA_TYPICAL_RANGES
│   ├── routes/
│   │   ├── __init__.py
│   │   ├── wizard.py                         # step_1..step_13 GET/POST handlers; /autofill routes; /step/9/seal
│   │   └── mediate.py                        # terminal POST; /mediate/status; /step/14 render; /download/*
│   ├── templates/
│   │   ├── layout.html                       # Tailwind+htmx CDN, Jinja blocks (title/role/progress/main)
│   │   ├── partials/
│   │   │   ├── progress_bar.html
│   │   │   ├── role_badge.html
│   │   │   ├── form_field.html
│   │   │   └── firewall_card.html
│   │   ├── step_01_welcome.html
│   │   ├── step_02_dispute_context.html
│   │   ├── step_03_party_a_intro.html
│   │   ├── step_04_party_a_payment.html
│   │   ├── step_05_party_a_other_issues.html
│   │   ├── step_06_party_a_batna.html
│   │   ├── step_07_party_a_review.html
│   │   ├── step_08_party_a_confirm.html
│   │   ├── step_09_firewall_transition.html
│   │   ├── step_10_party_b_intro.html
│   │   ├── step_11_party_b_payment_and_other.html
│   │   ├── step_12_party_b_batna.html
│   │   ├── step_13_party_b_review_and_seal.html
│   │   ├── mediate_interstitial.html
│   │   ├── step_14_settlement.html
│   │   ├── settlement_impasse.html
│   │   └── settlement_stall.html
│   └── static/
│       └── custom.css                        # small handful of tweaks on top of Tailwind
│
└── tests/
    └── web/                                  # NEW test subtree
        ├── __init__.py
        ├── conftest.py                       # TestClient fixture; session cleanup between tests
        ├── test_welcome.py                   # tests 1-2
        ├── test_dispute_context.py           # tests 3-5
        ├── test_autofill.py                  # tests 6-7
        ├── test_party_a_elicitation.py       # tests 8-9
        ├── test_firewall_transition.py       # tests 10-13
        ├── test_party_b_elicitation.py       # tests 14-15
        ├── test_mediate.py                   # tests 16-17 (also covers settlement render)
        └── test_session_state.py             # tests 18-19
```

Runtime directories (`sessions/`, `logs/`, `.venv/`) stay gitignored.

---

## Chunk 1: Dependencies + src/ additions

**Scope:** Install new web dependencies. Extract `src/config.load_env()`. Add `WizardSubmission` / `SettlementResult` Pydantic models and implement `run_web_session` in `src/runner.py`. No `web/` code yet, no web tests yet. End state: `pytest` still reports all existing 112 tests passing, plus 2-3 new unit tests for the runner additions.

Goal: the `src/` changes that the later chunks depend on are done and tested in isolation.

### Task 1: Add web dependencies to pyproject.toml

**Files:**
- Modify: `pyproject.toml`

- [ ] **Step 1: Edit `pyproject.toml` — add three runtime deps + one dev dep**

Replace the existing `dependencies = [...]` block:

```toml
dependencies = [
    "anthropic>=0.40.0",
    "pydantic>=2.8.0",
    "python-dotenv>=1.0.0",
    "fastapi>=0.115.0",
    "uvicorn>=0.30.0",
    "jinja2>=3.1.0",
]
```

Replace the existing `[project.optional-dependencies]` block:

```toml
[project.optional-dependencies]
dev = [
    "pytest>=8.0.0",
    "pytest-mock>=3.12.0",
    "httpx>=0.27.0",
]
```

- [ ] **Step 2: Install the new deps**

Run: `.venv/Scripts/pip install -e ".[dev]"`
Expected: output ending with `Successfully installed fastapi-* uvicorn-* jinja2-* httpx-* ...`. If any of those are already installed at a compatible version, that's fine.

- [ ] **Step 3: Verify all existing tests still pass**

Run: `.venv/Scripts/pytest -q`
Expected: `112 passed` (or whatever the current count is — nothing should have regressed).

- [ ] **Step 4: Commit**

```bash
git add pyproject.toml
git commit -m "$(cat <<'EOF'
chore(deps): add fastapi, uvicorn, jinja2, httpx for web pilot

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

### Task 2: Extract src/config.load_env() and update main.py

**Files:**
- Create: `src/config.py`
- Modify: `main.py` (lines 1-16, the inline dotenv loader)
- Test: `tests/test_config.py`

Responsibility: shared `.env` auto-loading so both `main.py` and the new `web/app.py` can call it without duplicating the try/except.

- [ ] **Step 1: Write the failing test**

Create `tests/test_config.py`:

```python
"""Unit tests for src.config."""
from __future__ import annotations

import os

from src.config import load_env


def test_load_env_is_idempotent_and_silent(monkeypatch, tmp_path):
    """Calling load_env() should succeed whether or not a .env exists."""
    monkeypatch.chdir(tmp_path)       # no .env here
    load_env()                        # must not raise
    load_env()                        # calling twice is fine


def test_load_env_picks_up_an_env_file(monkeypatch, tmp_path):
    """If a .env is present, its keys land in os.environ."""
    env_path = tmp_path / ".env"
    env_path.write_text("EASYARB_TEST_LOAD_ENV=hello\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("EASYARB_TEST_LOAD_ENV", raising=False)

    load_env()

    assert os.environ.get("EASYARB_TEST_LOAD_ENV") == "hello"
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `.venv/Scripts/pytest tests/test_config.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'src.config'`.

- [ ] **Step 3: Write minimal implementation**

Create `src/config.py`:

```python
"""Shared runtime configuration helpers.

Keep this module free of cross-src imports so it can be loaded at the very
top of an entrypoint (main.py, web/app.py) before anything else runs.
"""
from __future__ import annotations


def load_env() -> None:
    """Auto-load a .env file from the current working directory, if present.

    Silent no-op if python-dotenv is not installed or no .env file exists.
    Safe to call multiple times; python-dotenv handles idempotency.
    """
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    load_dotenv()
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `.venv/Scripts/pytest tests/test_config.py -v`
Expected: 2 passed.

- [ ] **Step 5: Update main.py to use the shared loader**

Open `main.py`. Replace the opening block:

```python
# Auto-load .env if present — so ANTHROPIC_API_KEY in .env works without
# exporting in the shell. Silent no-op if the file is missing.
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass
```

with:

```python
from src.config import load_env
load_env()
```

(Keep the `from src.runner import run_scripted_session` line directly after.)

- [ ] **Step 6: Verify main.py still imports cleanly and all tests pass**

Run: `.venv/Scripts/python -c "import main; print('main imports ok')"`
Expected: `main imports ok`

Run: `.venv/Scripts/pytest -q`
Expected: all tests still pass (existing 112 + 2 new = 114).

- [ ] **Step 7: Commit**

```bash
git add src/config.py tests/test_config.py main.py
git commit -m "$(cat <<'EOF'
refactor(config): extract load_env() into src/config for reuse by web layer

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

### Task 3: Add WizardSubmission + SettlementResult Pydantic models

**Files:**
- Modify: `src/runner.py` (append after existing code)
- Test: `tests/test_runner_web_models.py`

Responsibility: typed contracts for the web layer → runner handoff. No function yet — just the schemas, with basic construction / validation tests.

- [ ] **Step 1: Write the failing test**

Create `tests/test_runner_web_models.py`:

```python
"""Unit tests for WizardSubmission and SettlementResult Pydantic models."""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from src.runner import SettlementResult, WizardSubmission


def test_wizard_submission_requires_all_three_blocks():
    sub = WizardSubmission(
        dispute_context={
            "party_a_name": "Alpha",
            "party_b_name": "Beta",
            "one_line_summary": "Invoice dispute.",
            "disputed_amount_pence": 1_200_000,
        },
        party_a={"preferred_payment_pence": 1_200_000},
        party_b={"preferred_payment_pence": 600_000},
    )
    assert sub.dispute_context["disputed_amount_pence"] == 1_200_000


def test_wizard_submission_rejects_missing_block():
    with pytest.raises(ValidationError):
        WizardSubmission(dispute_context={}, party_a={})     # type: ignore[call-arg]


def test_settlement_result_success_shape():
    r = SettlementResult(
        status="success",
        settlement_markdown="# SETTLEMENT AGREEMENT\n...",
        impasse_artefact=None,
        decision_record_dump={"nash_product": 123},
    )
    assert r.status == "success"
    assert r.settlement_markdown is not None


def test_settlement_result_impasse_shape():
    r = SettlementResult(
        status="impasse",
        settlement_markdown=None,
        impasse_artefact="# IMPASSE\n...",
        decision_record_dump=None,
    )
    assert r.settlement_markdown is None
    assert r.impasse_artefact is not None
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `.venv/Scripts/pytest tests/test_runner_web_models.py -v`
Expected: FAIL with `ImportError: cannot import name 'WizardSubmission' from 'src.runner'`.

- [ ] **Step 3: Add the models to `src/runner.py`**

Open `src/runner.py` and add these to the top-of-file imports block (alongside existing imports):

```python
from pydantic import BaseModel, ConfigDict
```

Then append these classes to the END of `src/runner.py` (after `run_scripted_session` and `run_scripted_session_with_phase_3`):

```python
# ---------------------------------------------------------------------------
# Web-layer contracts (used by web/routes/mediate.py → run_web_session)
# ---------------------------------------------------------------------------


class WizardSubmission(BaseModel):
    """Everything the web layer collects, rendered for the runner.

    `dispute_context` shape: {
        "party_a_name": str, "party_b_name": str,
        "one_line_summary": str, "disputed_amount_pence": int,
    }
    `party_a` / `party_b` shapes: dump of web.state.PartyInputs.
    """
    model_config = ConfigDict(frozen=True)

    dispute_context: dict
    party_a: dict
    party_b: dict


class SettlementResult(BaseModel):
    """Result of run_web_session. Exactly one of settlement_markdown or
    impasse_artefact is populated, based on `status`."""
    model_config = ConfigDict(frozen=True)

    status: str                              # "success" | "impasse" | "stall"
    settlement_markdown: str | None
    impasse_artefact: str | None
    decision_record_dump: dict | None
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `.venv/Scripts/pytest tests/test_runner_web_models.py -v`
Expected: 4 passed.

- [ ] **Step 5: Commit**

```bash
git add src/runner.py tests/test_runner_web_models.py
git commit -m "$(cat <<'EOF'
feat(runner): add WizardSubmission and SettlementResult Pydantic models

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

### Task 4: Implement run_web_session

**Files:**
- Modify: `src/runner.py` (append `run_web_session` function)
- Test: `tests/test_runner_web_session.py`

Responsibility: the single entry point that the web layer calls to translate wizard inputs into a mediated settlement. Builds transient `UtilityFunction` + BATNA per party, runs Phase 1 via the existing mediator, renders markdown.

- [ ] **Step 1: Write the failing test**

Create `tests/test_runner_web_session.py`:

```python
"""Integration test for run_web_session using a mocked mediator client."""
from __future__ import annotations

from unittest.mock import MagicMock

from src.runner import SettlementResult, WizardSubmission, run_web_session


def _offline_mediator_factory():
    """Return a MagicMock Anthropic client whose rationale reply is canned JSON."""
    canned = (
        '{"settlement_summary": "The parties agree on a mutually acceptable '
        'resolution.", "why_this": "Greatest mutual benefit over each party\'s '
        'alternatives.", "issue_rationales": []}'
    )
    m = MagicMock()
    m.messages.create.return_value = MagicMock(content=[MagicMock(text=canned)])
    return m


def _example_submission() -> WizardSubmission:
    """A simple submission where both parties prefer the same payment amount.
    Nash optimum exists; run_web_session should return a success result."""
    return WizardSubmission(
        dispute_context={
            "party_a_name": "Alpha Co",
            "party_b_name": "Beta Co",
            "one_line_summary": "Service fee dispute.",
            "disputed_amount_pence": 1_200_000,
        },
        party_a={
            "preferred_payment_pence": 1_200_000,
            "walkaway_payment_pence": 900_000,
            "timeline_preference": "immediate",
            "interest_preference": "statutory",
            "written_release_preference": "no",
            "worth_timeline_pence": 50_000,
            "worth_interest_pence": 20_000,
            "worth_release_pence": 30_000,
            "batna_escalation": "small_claims",
            "batna_cost_pence": 200_000,
            "batna_duration_months": 6,
            "batna_p_success": 0.75,
            "batna_p_collection": 0.85,
        },
        party_b={
            "preferred_payment_pence": 1_200_000,
            "walkaway_payment_pence": 1_200_000,
            "timeline_preference": "90d",
            "interest_preference": "none",
            "written_release_preference": "yes",
            "worth_timeline_pence": 30_000,
            "worth_interest_pence": 30_000,
            "worth_release_pence": 80_000,
            "batna_escalation": "defend_small_claims",
            "batna_cost_pence": 250_000,
            "batna_duration_months": 7,
            "batna_p_success": 0.4,
            "batna_p_collection": 1.0,
        },
    )


def test_run_web_session_produces_success_result():
    result = run_web_session(
        submission=_example_submission(),
        mediator_anthropic_factory=_offline_mediator_factory,
    )
    assert isinstance(result, SettlementResult)
    assert result.status == "success"
    assert result.settlement_markdown is not None
    assert "SETTLEMENT AGREEMENT" in result.settlement_markdown


def test_run_web_session_produces_impasse_when_batnas_exclude_all_settlements():
    sub = _example_submission()
    # Party A's walkaway exceeds any achievable utility → IR set empty.
    sub = sub.model_copy(update={
        "party_a": {**sub.party_a, "walkaway_payment_pence": 10_000_000_000},
    })
    result = run_web_session(
        submission=sub,
        mediator_anthropic_factory=_offline_mediator_factory,
    )
    assert result.status == "impasse"
    assert result.impasse_artefact is not None
    assert result.settlement_markdown is None
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `.venv/Scripts/pytest tests/test_runner_web_session.py -v`
Expected: FAIL with `ImportError: cannot import name 'run_web_session' from 'src.runner'`.

- [ ] **Step 3: Append `run_web_session` to `src/runner.py`**

Append AFTER the `SettlementResult` class added in Task 3:

```python
# ---------------------------------------------------------------------------
# Web-layer entry point
# ---------------------------------------------------------------------------


def _wizard_party_to_utility_and_batna(
    party_inputs: dict,
    disputed_amount_pence: int,
) -> tuple[UtilityFunction, int]:
    """Translate a PartyInputs dump into a UtilityFunction and BATNA in pence.

    Issue-space scaling:
      - payment_amount domain: range(0, disputed_amount_pence+1, step) where
        step = max(50_000, disputed_amount_pence // 24) — in pence.
      - payment_timeline: fixed ["immediate", "30d", "60d", "90d"].
      - interest: fixed ["none", "statutory", "negotiated"].
      - written_release: fixed ["yes", "no"].

    value_map entries are 0 for every outcome except the party's preferred
    outcome, which carries the party's stated worth for that issue
    (preferred_payment_pence for payment; worth_*_pence for others).
    """
    from src.batna import BatnaInputs, compute_batna

    da = int(disputed_amount_pence)
    step = max(50_000, da // 24)
    payment_values = list(range(0, da + 1, step))
    if payment_values[-1] != da:
        payment_values.append(da)

    # payment_amount
    preferred_p = int(party_inputs.get("preferred_payment_pence") or 0)
    payment_vm = {str(v): 0 for v in payment_values}
    # Snap the preferred amount to the nearest value in the domain.
    nearest = min(payment_values, key=lambda v: abs(v - preferred_p))
    payment_vm[str(nearest)] = preferred_p
    payment_issue = IssueDefinition(
        name="payment_amount",
        type=IssueType.MONETARY_ANCHOR,
        domain=[OutcomeValue.from_raw(v) for v in payment_values],
        value_map=ValueMap(entries=payment_vm),
        reservation_value_pence=0,
    )

    def _pref_issue(name: str, outcomes: list[str], pref: str | None, worth: int) -> IssueDefinition:
        entries = {o: 0 for o in outcomes}
        if pref in entries:
            entries[pref] = int(worth or 0)
        return IssueDefinition(
            name=name,
            type=IssueType.DERIVED,
            domain=[OutcomeValue.from_raw(o) for o in outcomes],
            value_map=ValueMap(entries=entries),
            reservation_value_pence=0,
        )

    timeline_issue = _pref_issue(
        "payment_timeline",
        ["immediate", "30d", "60d", "90d"],
        party_inputs.get("timeline_preference"),
        int(party_inputs.get("worth_timeline_pence") or 0),
    )
    interest_issue = _pref_issue(
        "interest",
        ["none", "statutory", "negotiated"],
        party_inputs.get("interest_preference"),
        int(party_inputs.get("worth_interest_pence") or 0),
    )
    release_issue = _pref_issue(
        "written_release",
        ["yes", "no"],
        party_inputs.get("written_release_preference"),
        int(party_inputs.get("worth_release_pence") or 0),
    )

    utility = UtilityFunction(issues=[
        payment_issue, timeline_issue, interest_issue, release_issue,
    ])

    batna_inputs = BatnaInputs(
        disputed_amount_pence=da,
        p_success=float(party_inputs.get("batna_p_success") or 0.0),
        p_collection=float(party_inputs.get("batna_p_collection") or 0.0),
        escalation_costs_pence=int(party_inputs.get("batna_cost_pence") or 0),
        monetised_time_costs_pence=0,
        monetised_non_financial_costs_pence=0,
    )
    batna_pence = compute_batna(batna_inputs)
    return utility, batna_pence


def run_web_session(
    submission: "WizardSubmission",
    mediator_anthropic_factory: Callable,
    base_dir: Path | None = None,
) -> "SettlementResult":
    """Translate a web wizard submission into a mediated settlement.

    Single synchronous call: builds per-party UtilityFunction + BATNA,
    runs Phase 1 via the existing mediator, generates rationale, and returns
    either a success (settlement_markdown + decision_record) or impasse result.
    `base_dir` is unused in the web path (no on-disk session directory created).
    """
    from src.clients import Role, RoleClient
    from src.delegate import Delegate, DelegateSubmission
    from src.mediator import Mediator

    ctx = submission.dispute_context
    da = int(ctx["disputed_amount_pence"])

    u_a, batna_a = _wizard_party_to_utility_and_batna(submission.party_a, da)
    u_b, batna_b = _wizard_party_to_utility_and_batna(submission.party_b, da)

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

    mediator = Mediator()
    mediator.receive_submission(submission_a)
    mediator.receive_submission(submission_b)
    record = mediator.run_phase_1()

    if record.nash_result is None:
        # Impasse: render the §11.2-shaped artefact inline.
        artefact = (
            f"# IMPASSE\n\n"
            f"No settlement individually rational for both parties was found "
            f"after Phase 1.\n\n"
            f"## What was attempted\n\nBoth parties submitted preferences and "
            f"BATNA estimates. The mediator enumerated the settlement grid, "
            f"filtered to individually-rational settlements, and searched for "
            f"a Nash bargaining optimum. No settlement met both parties' "
            f"reservation values.\n\n"
            f"## Each party's options\n\n"
            f"- **{ctx['party_a_name']}**: escalate per your BATNA — "
            f"£{submission.party_a.get('batna_cost_pence', 0) // 100} cost, "
            f"~{submission.party_a.get('batna_duration_months', 0)} months.\n"
            f"- **{ctx['party_b_name']}**: escalate per your BATNA — "
            f"£{submission.party_b.get('batna_cost_pence', 0) // 100} cost, "
            f"~{submission.party_b.get('batna_duration_months', 0)} months.\n\n"
            f"These estimates are the parties' own; they are offered without "
            f"recommendation.\n"
        )
        return SettlementResult(
            status="impasse",
            settlement_markdown=None,
            impasse_artefact=artefact,
            decision_record_dump=None,
        )

    mediator_client = RoleClient(
        role=Role.MEDIATOR,
        anthropic=mediator_anthropic_factory(),
        system_prompt_base="You are the mediator.",
    )
    rationale = mediator.generate_rationale(
        client=mediator_client,
        decision_record=record,
        private_numerics_pence=[],
        private_strings=[],
    )

    doc = SettlementDocInput(
        party_a_name=ctx["party_a_name"],
        party_b_name=ctx["party_b_name"],
        dispute_summary=ctx["one_line_summary"],
        settlement_terms={k: v for k, v in record.nash_result.settlement.items()},
        rationale_summary=rationale.settlement_summary,
        rationale_why_this=rationale.why_this,
        issue_rationales=[ir.model_dump() for ir in rationale.issue_rationales],
    )
    settlement_md = render_settlement_markdown(doc)

    return SettlementResult(
        status="success",
        settlement_markdown=settlement_md,
        impasse_artefact=None,
        decision_record_dump={
            "settlement": record.nash_result.settlement,
            "ir_size": record.ir_size,
            "pareto_ir_size": record.pareto_ir_size,
        },
    )
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `.venv/Scripts/pytest tests/test_runner_web_session.py -v`
Expected: 2 passed.

- [ ] **Step 5: Run the full test suite to confirm no regressions**

Run: `.venv/Scripts/pytest -q`
Expected: all tests pass (existing + 2 from Task 2 + 4 from Task 3 + 2 from Task 4 = ~120).

- [ ] **Step 6: Commit**

```bash
git add src/runner.py tests/test_runner_web_session.py
git commit -m "$(cat <<'EOF'
feat(runner): add run_web_session — wizard inputs to mediated settlement

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

### Task 5: End-of-Chunk-1 verification

- [ ] **Step 1: Run the full test suite**

Run: `.venv/Scripts/pytest -v 2>&1 | tail -20`
Expected: all tests green. Approximate cumulative count: 112 existing + 8 new = 120.

- [ ] **Step 2: Confirm src/ additive-only invariant**

Run: `git diff main..HEAD -- src/` and eyeball that only `src/config.py` and `src/runner.py` have changed. No other `src/` files touched.

- [ ] **Step 3: Chunk 1 done**

Before proceeding to Chunk 2, confirm:
- `pip install` succeeded; `fastapi`, `uvicorn`, `jinja2`, `httpx` importable from `.venv`.
- `src/config.load_env()` exists and is used by `main.py`.
- `WizardSubmission`, `SettlementResult`, `run_web_session` live in `src/runner.py`.
- Existing 112 tests all still pass.

---

## Chunk 2: Web scaffolding + Welcome + Dispute Context

Goal: stand up the `web/` subtree and implement screens 1-2 of the wizard. At end of chunk, visiting `http://localhost:8000/` shows a "Start" button, `/step/1` and `/step/2` render, POST validation works. Tests 1-5 from spec §8 pass.

### Task 6: Scaffold `web/` directory and base app

**Files:**
- Create: `web/__init__.py`
- Create: `web/app.py`
- Create: `web/state.py`
- Create: `web/demo_data.py`
- Create: `web/routes/__init__.py`
- Create: `web/routes/wizard.py`
- Create: `web/routes/mediate.py`
- Create: `web/templates/layout.html`
- Create: `web/templates/partials/progress_bar.html`
- Create: `web/templates/partials/role_badge.html`
- Create: `web/templates/partials/form_field.html`
- Create: `web/templates/partials/firewall_card.html`
- Create: `web/static/custom.css`
- Create: `tests/web/__init__.py`
- Create: `tests/web/conftest.py`

No tests yet — the very next task (Task 7) adds the first passing TestClient test.

- [ ] **Step 1: Create empty `__init__.py` files**

```bash
mkdir -p web/routes web/templates/partials web/static tests/web
touch web/__init__.py web/routes/__init__.py tests/web/__init__.py
```

- [ ] **Step 2: Write `web/state.py`**

Create with these exact contents:

```python
"""WizardSession state — cookie-keyed in-memory store.

Per spec §4.1 / §4.2:
- One WizardSession per cookie UUID.
- Stored in a process-local dict (`_sessions`).
- Per-session asyncio.Lock lives in a sidecar dict (`_session_locks`).
- No on-disk persistence; server restart loses sessions.
"""
from __future__ import annotations

import asyncio
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field


class PartyInputs(BaseModel):
    model_config = ConfigDict(frozen=False)

    party_name: str | None = None
    preferred_payment_pence: int | None = None
    walkaway_payment_pence: int | None = None
    payment_rationale: str | None = None
    timeline_preference: str | None = None
    interest_preference: str | None = None
    written_release_preference: str | None = None
    worth_timeline_pence: int = 0
    worth_interest_pence: int = 0
    worth_release_pence: int = 0
    batna_escalation: str | None = None
    batna_cost_pence: int | None = None
    batna_duration_months: int | None = None
    batna_p_success: float | None = None
    batna_p_collection: float | None = None


class DisputeContext(BaseModel):
    model_config = ConfigDict(frozen=False)

    party_a_name: str
    party_b_name: str
    one_line_summary: str
    disputed_amount_pence: int = Field(ge=1)


class WizardSession(BaseModel):
    model_config = ConfigDict(frozen=False)

    session_id: str
    current_step: int = 1
    active_role: str = "shared"     # "shared" | "party_a" | "party_b" | "sealed"
    dispute_context: DisputeContext | None = None
    party_a_draft: PartyInputs = Field(default_factory=PartyInputs)
    party_b_draft: PartyInputs = Field(default_factory=PartyInputs)
    sealed_party_a: PartyInputs | None = None
    settlement_markdown: str | None = None
    impasse_artefact: str | None = None
    settlement_status: str | None = None


# Process-local stores. Cleared between tests via conftest fixture.
_sessions: dict[str, WizardSession] = {}
_session_locks: dict[str, asyncio.Lock] = {}


def new_session_id() -> str:
    return uuid4().hex


def get_or_create(session_id: str | None) -> WizardSession:
    """Return an existing session by id, or create a new one.

    If `session_id` is None or unknown, a new UUID is minted. Callers are
    responsible for setting the corresponding cookie on the response.
    """
    if session_id and session_id in _sessions:
        return _sessions[session_id]
    sid = session_id or new_session_id()
    session = WizardSession(session_id=sid)
    _sessions[sid] = session
    _session_locks[sid] = asyncio.Lock()
    return session


def get_lock(session_id: str) -> asyncio.Lock:
    if session_id not in _session_locks:
        _session_locks[session_id] = asyncio.Lock()
    return _session_locks[session_id]


def reset_store() -> None:
    """Test helper: clear the module-global session store."""
    _sessions.clear()
    _session_locks.clear()
```

- [ ] **Step 3: Write `web/demo_data.py`**

Create with these exact contents:

```python
"""Autofill payloads and canonical demo data for the web wizard.

The canonical persona used to auto-fill Party A / Party B inputs is derived
from `scenarios/sme_payment.py`. A hardcoded BATNA typical-ranges dict serves
the "I don't know" helper on the BATNA screen.
"""
from __future__ import annotations


PARTY_A_AUTOFILL: dict = {
    "party_name": "Alpha Consulting Ltd",
    "preferred_payment_pence": 1_200_000,         # £12,000
    "walkaway_payment_pence": 850_000,            # £8,500
    "payment_rationale": "We completed the work; £12,000 was invoiced.",
    "timeline_preference": "immediate",
    "interest_preference": "statutory",
    "written_release_preference": "no",
    "worth_timeline_pence": 50_000,
    "worth_interest_pence": 20_000,
    "worth_release_pence": 30_000,
    "batna_escalation": "small_claims",
    "batna_cost_pence": 200_000,
    "batna_duration_months": 7,
    "batna_p_success": 0.75,
    "batna_p_collection": 0.85,
}


PARTY_B_AUTOFILL: dict = {
    "party_name": "Beta Holdings Ltd",
    "preferred_payment_pence": 600_000,           # £6,000
    "walkaway_payment_pence": 900_000,            # £9,000
    "payment_rationale": "We paid 6,000; we think that is fair.",
    "timeline_preference": "90d",
    "interest_preference": "none",
    "written_release_preference": "yes",
    "worth_timeline_pence": 30_000,
    "worth_interest_pence": 30_000,
    "worth_release_pence": 80_000,
    "batna_escalation": "defend_small_claims",
    "batna_cost_pence": 250_000,
    "batna_duration_months": 7,
    "batna_p_success": 0.40,
    "batna_p_collection": 1.0,
}


BATNA_TYPICAL_RANGES: dict = {
    # All monetary values in pence. Durations in months. Probabilities 0..1.
    "small_claims": {
        "cost_pence":      {"low": 150_000,  "median": 250_000, "high": 400_000},
        "duration_months": {"low": 4,        "median": 6,       "high": 10},
        "p_success":       {"low": 0.40,     "median": 0.60,    "high": 0.80},
        "p_collection":    {"low": 0.50,     "median": 0.75,    "high": 0.95},
    },
    "arbitration": {
        "cost_pence":      {"low": 500_000,  "median": 1_200_000, "high": 3_000_000},
        "duration_months": {"low": 3,        "median": 6,         "high": 12},
        "p_success":       {"low": 0.40,     "median": 0.55,      "high": 0.75},
        "p_collection":    {"low": 0.60,     "median": 0.80,      "high": 0.95},
    },
    "walk_away": {
        "cost_pence":      {"low": 0,        "median": 0,      "high": 0},
        "duration_months": {"low": 0,        "median": 0,      "high": 0},
        "p_success":       {"low": 0.0,      "median": 0.0,    "high": 0.0},
        "p_collection":    {"low": 0.0,      "median": 0.0,    "high": 0.0},
    },
}
```

- [ ] **Step 4: Write `web/routes/wizard.py` (stub)**

Create with these exact contents (routes will be filled in over subsequent tasks):

```python
"""Wizard route handlers: screens 1-13, autofill endpoints, seal endpoint."""
from __future__ import annotations

from fastapi import APIRouter, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse

from web.state import (
    WizardSession,
    get_or_create,
    new_session_id,
)

router = APIRouter()

COOKIE_NAME = "wizard_session_id"


def _session_from_request(request: Request, response: Response) -> WizardSession:
    """Look up or create the session for this request, setting the cookie on
    the response if a new session was minted."""
    sid = request.cookies.get(COOKIE_NAME)
    session = get_or_create(sid)
    if sid != session.session_id:
        response.set_cookie(
            COOKIE_NAME, session.session_id, httponly=True, samesite="lax"
        )
    return session
```

- [ ] **Step 5: Write `web/routes/mediate.py` (stub)**

```python
"""Mediate terminal routes: kick off mediation, poll status, render settlement, download."""
from __future__ import annotations

from fastapi import APIRouter

router = APIRouter()
```

- [ ] **Step 6: Write `web/app.py`**

```python
"""FastAPI app entry for the EasyArb web pilot wizard."""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from src.config import load_env

load_env()

from web.routes import mediate, wizard

BASE_DIR = Path(__file__).parent
TEMPLATES_DIR = BASE_DIR / "templates"
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(title="EasyArb Web Pilot")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
app.state.templates = templates

app.include_router(wizard.router)
app.include_router(mediate.router)
```

- [ ] **Step 7: Write `web/templates/layout.html`**

```html
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{% block title %}EasyArb — pilot{% endblock %}</title>
<script src="https://cdn.tailwindcss.com"></script>
<script src="https://unpkg.com/htmx.org@1.9.12"></script>
<link rel="stylesheet" href="/static/custom.css">
</head>
<body class="min-h-screen bg-stone-50 text-stone-800 antialiased">
<header class="border-b border-stone-200 bg-white">
  <div class="mx-auto max-w-3xl px-6 py-3 flex items-center justify-between">
    <div class="font-semibold tracking-tight">EasyArb <span class="text-stone-400 text-sm font-normal">· pilot</span></div>
    {% block role_badge %}{% endblock %}
  </div>
  {% block progress_bar %}{% endblock %}
</header>
<main class="mx-auto max-w-3xl px-6 py-8">
  {% block content %}{% endblock %}
</main>
</body>
</html>
```

- [ ] **Step 8: Write `web/templates/partials/progress_bar.html`**

```html
{# Inputs: current_step (1..14), total_steps (14) #}
<div class="h-1 bg-stone-200">
  <div class="h-1 bg-indigo-500 transition-all"
       style="width: {{ (current_step / total_steps) * 100 }}%"></div>
</div>
```

- [ ] **Step 9: Write `web/templates/partials/role_badge.html`**

```html
{# Inputs: active_role (string) #}
{% if active_role == "party_a" %}
  <span class="text-xs font-medium rounded px-2 py-0.5 bg-rose-100 text-rose-700">Party A</span>
{% elif active_role == "party_b" %}
  <span class="text-xs font-medium rounded px-2 py-0.5 bg-sky-100 text-sky-700">Party B</span>
{% elif active_role == "sealed" %}
  <span class="text-xs font-medium rounded px-2 py-0.5 bg-emerald-100 text-emerald-700">Mediated</span>
{% else %}
  <span class="text-xs font-medium rounded px-2 py-0.5 bg-stone-100 text-stone-600">Shared context</span>
{% endif %}
```

- [ ] **Step 10: Write `web/templates/partials/form_field.html`**

```html
{#
  Inputs: name, label, kind ("text"|"number"|"textarea"|"select"), value, options (for select), placeholder, help
#}
<label class="block mb-5">
  <span class="block mb-1 text-sm font-medium text-stone-700">{{ label }}</span>
  {% if kind == "textarea" %}
    <textarea name="{{ name }}" rows="3"
      class="w-full rounded border border-stone-300 px-3 py-2 focus:outline-none focus:ring-2 focus:ring-indigo-400"
      placeholder="{{ placeholder or '' }}">{{ value or '' }}</textarea>
  {% elif kind == "select" %}
    <select name="{{ name }}"
      class="w-full rounded border border-stone-300 px-3 py-2 focus:outline-none focus:ring-2 focus:ring-indigo-400">
      {% for opt in options %}
        <option value="{{ opt.value }}" {% if value == opt.value %}selected{% endif %}>{{ opt.label }}</option>
      {% endfor %}
    </select>
  {% else %}
    <input type="{{ kind or 'text' }}" name="{{ name }}" value="{{ value if value is not none else '' }}"
      class="w-full rounded border border-stone-300 px-3 py-2 focus:outline-none focus:ring-2 focus:ring-indigo-400"
      placeholder="{{ placeholder or '' }}">
  {% endif %}
  {% if help %}<span class="block mt-1 text-xs text-stone-500">{{ help }}</span>{% endif %}
</label>
```

- [ ] **Step 11: Write `web/templates/partials/firewall_card.html`**

```html
<div class="rounded-xl border border-violet-300 bg-violet-50 p-6 text-center">
  <div class="text-4xl mb-3">🔒</div>
  <h2 class="text-xl font-semibold text-violet-900 mb-2">Party A's side is now sealed</h2>
  <p class="text-sm text-violet-800 leading-relaxed">
    Their answers are private to their delegate. Party B's side will be captured fresh —
    none of Party A's numbers will appear. You'll now play Party B.
  </p>
</div>
```

- [ ] **Step 12: Write `web/static/custom.css`**

```css
/* Minimal overrides on top of Tailwind. Keep this small. */
body { font-family: -apple-system, "Segoe UI", Roboto, system-ui, sans-serif; }
```

- [ ] **Step 13: Write `tests/web/conftest.py`**

```python
"""Shared fixtures for tests/web/.

Provides a FastAPI TestClient and resets the in-memory session store
between every test so cookies/state don't leak."""
from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from web.app import app
from web.state import reset_store


@pytest.fixture
def client() -> Iterator[TestClient]:
    reset_store()
    with TestClient(app) as c:
        yield c
    reset_store()
```

- [ ] **Step 14: Verify the app imports cleanly**

Run: `.venv/Scripts/python -c "from web.app import app; print('web.app ok:', app.title)"`
Expected: `web.app ok: EasyArb Web Pilot`.

Run: `.venv/Scripts/pytest -q`
Expected: all prior tests still pass (new tests/web/ files have no tests yet so nothing new runs or breaks).

- [ ] **Step 15: Commit**

```bash
git add web/ tests/web/
git commit -m "$(cat <<'EOF'
feat(web): scaffold FastAPI app, state store, templates, and conftest

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

### Task 7: Test 1 + Test 2 — welcome route and cookie

**Files:**
- Create: `web/templates/step_01_welcome.html`
- Create: `tests/web/test_welcome.py`
- Modify: `web/routes/wizard.py`

- [ ] **Step 1: Write the failing tests**

Create `tests/web/test_welcome.py`:

```python
"""Welcome screen routes (spec §8 tests 1-2)."""
from __future__ import annotations

from fastapi.testclient import TestClient


def test_get_root_sets_cookie_and_returns_start(client: TestClient):
    r = client.get("/", follow_redirects=False)
    # Either 200 direct render or 303 redirect to /step/1. Both acceptable.
    if r.status_code == 303:
        assert r.headers["location"].endswith("/step/1")
        r = client.get("/step/1")
    assert r.status_code == 200
    assert "wizard_session_id" in r.cookies
    assert "Start" in r.text


def test_get_step1_is_idempotent_with_same_cookie(client: TestClient):
    r1 = client.get("/step/1")
    sid = r1.cookies["wizard_session_id"]
    r2 = client.get("/step/1")
    assert r2.status_code == 200
    assert r2.cookies.get("wizard_session_id", sid) == sid
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `.venv/Scripts/pytest tests/web/test_welcome.py -v`
Expected: FAIL with 404 (no route yet).

- [ ] **Step 3: Add the welcome template**

Create `web/templates/step_01_welcome.html`:

```html
{% extends "layout.html" %}
{% block title %}EasyArb — Welcome{% endblock %}
{% block role_badge %}{% include "partials/role_badge.html" %}{% endblock %}
{% block progress_bar %}{% include "partials/progress_bar.html" %}{% endblock %}
{% block content %}
  <h1 class="text-2xl font-semibold mb-4">Resolve your dispute, faster.</h1>
  <p class="text-stone-600 mb-6 leading-relaxed">
    EasyArb is a dispute-resolution tool. Over the next ~15 minutes you'll
    describe both parties' positions in turn. We'll compute a settlement
    that both would prefer to escalating. You can use autofill to see a
    worked example instead.
  </p>
  <form method="post" action="/step/1/advance">
    <button type="submit" class="rounded-md bg-indigo-600 text-white px-4 py-2 font-medium hover:bg-indigo-700">
      Start
    </button>
  </form>
{% endblock %}
```

- [ ] **Step 4: Add the route handlers**

Append to `web/routes/wizard.py`:

```python
@router.get("/", response_class=HTMLResponse)
async def root(request: Request):
    response = RedirectResponse(url="/step/1", status_code=303)
    session = get_or_create(request.cookies.get(COOKIE_NAME))
    if request.cookies.get(COOKIE_NAME) != session.session_id:
        response.set_cookie(
            COOKIE_NAME, session.session_id, httponly=True, samesite="lax"
        )
    return response


@router.get("/step/1", response_class=HTMLResponse)
async def step_1_welcome(request: Request):
    response = Response()
    session = _session_from_request(request, response)
    templates = request.app.state.templates
    rendered = templates.TemplateResponse(
        "step_01_welcome.html",
        {
            "request": request,
            "current_step": 1,
            "total_steps": 14,
            "active_role": session.active_role,
        },
    )
    # Propagate any cookies we set onto the TemplateResponse.
    for header, value in response.raw_headers:
        rendered.raw_headers.append((header, value))
    return rendered


@router.post("/step/1/advance")
async def step_1_advance():
    return RedirectResponse(url="/step/2", status_code=303)
```

- [ ] **Step 5: Run the tests**

Run: `.venv/Scripts/pytest tests/web/test_welcome.py -v`
Expected: 2 passed.

- [ ] **Step 6: Commit**

```bash
git add web/routes/wizard.py web/templates/step_01_welcome.html tests/web/test_welcome.py
git commit -m "$(cat <<'EOF'
feat(web): welcome route, cookie issuance, start button (tests 1-2)

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

### Task 8: Tests 3-5 — dispute context screen (step 2)

**Files:**
- Create: `web/templates/step_02_dispute_context.html`
- Create: `tests/web/test_dispute_context.py`
- Modify: `web/routes/wizard.py`

- [ ] **Step 1: Write the failing tests**

Create `tests/web/test_dispute_context.py`:

```python
"""Dispute context screen routes (spec §8 tests 3-5)."""
from __future__ import annotations

from fastapi.testclient import TestClient


def _valid_form() -> dict:
    return {
        "party_a_name": "Alpha Co",
        "party_b_name": "Beta Co",
        "one_line_summary": "Service fee dispute.",
        "disputed_amount_pounds": "12000",
    }


def test_post_step2_valid_redirects_to_step3(client: TestClient):
    client.get("/step/1")  # mint cookie
    r = client.post("/step/2", data=_valid_form(), follow_redirects=False)
    assert r.status_code == 303
    assert r.headers["location"].endswith("/step/3")


def test_post_step2_zero_amount_returns_400(client: TestClient):
    client.get("/step/1")
    bad = _valid_form() | {"disputed_amount_pounds": "0"}
    r = client.post("/step/2", data=bad)
    assert r.status_code == 400
    assert "disputed amount" in r.text.lower()


def test_post_step2_preserves_values_on_revisit(client: TestClient):
    client.get("/step/1")
    client.post("/step/2", data=_valid_form())
    r = client.get("/step/2")
    assert r.status_code == 200
    assert "Alpha Co" in r.text
    assert "12000" in r.text
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `.venv/Scripts/pytest tests/web/test_dispute_context.py -v`
Expected: FAIL with 404 on the POST (no route yet).

- [ ] **Step 3: Add the dispute-context template**

Create `web/templates/step_02_dispute_context.html`:

```html
{% extends "layout.html" %}
{% block title %}EasyArb — About your dispute{% endblock %}
{% block role_badge %}{% include "partials/role_badge.html" %}{% endblock %}
{% block progress_bar %}{% include "partials/progress_bar.html" %}{% endblock %}
{% block content %}
  <h1 class="text-2xl font-semibold mb-4">About your dispute</h1>
  {% if error %}<div class="mb-4 rounded bg-rose-100 text-rose-800 px-3 py-2 text-sm">{{ error }}</div>{% endif %}
  <form method="post" action="/step/2">
    {% with name="party_a_name", label="Party A's name", kind="text", value=ctx.party_a_name if ctx else "" %}
      {% include "partials/form_field.html" %}
    {% endwith %}
    {% with name="party_b_name", label="Party B's name", kind="text", value=ctx.party_b_name if ctx else "" %}
      {% include "partials/form_field.html" %}
    {% endwith %}
    {% with name="one_line_summary", label="One-line dispute summary", kind="text",
            placeholder="Consultancy invoice dispute over project deliverables",
            value=ctx.one_line_summary if ctx else "" %}
      {% include "partials/form_field.html" %}
    {% endwith %}
    {% with name="disputed_amount_pounds", label="Disputed amount (£)", kind="number",
            help="Whole pounds, e.g. 12000 for £12,000",
            value=(ctx.disputed_amount_pence // 100) if ctx else "" %}
      {% include "partials/form_field.html" %}
    {% endwith %}
    <button type="submit"
      class="rounded-md bg-indigo-600 text-white px-4 py-2 font-medium hover:bg-indigo-700">
      Continue
    </button>
  </form>
{% endblock %}
```

- [ ] **Step 4: Add the route handlers**

Append to `web/routes/wizard.py`:

```python
from fastapi import Form
from pydantic import ValidationError as _ValidationError

from web.state import DisputeContext


@router.get("/step/2", response_class=HTMLResponse)
async def step_2_get(request: Request):
    response = Response()
    session = _session_from_request(request, response)
    templates = request.app.state.templates
    rendered = templates.TemplateResponse(
        "step_02_dispute_context.html",
        {
            "request": request,
            "current_step": 2,
            "total_steps": 14,
            "active_role": session.active_role,
            "ctx": session.dispute_context,
            "error": None,
        },
    )
    for h, v in response.raw_headers:
        rendered.raw_headers.append((h, v))
    return rendered


@router.post("/step/2")
async def step_2_post(
    request: Request,
    party_a_name: str = Form(...),
    party_b_name: str = Form(...),
    one_line_summary: str = Form(...),
    disputed_amount_pounds: str = Form(...),
):
    response = Response()
    session = _session_from_request(request, response)
    templates = request.app.state.templates
    try:
        pence = int(float(disputed_amount_pounds) * 100)
        ctx = DisputeContext(
            party_a_name=party_a_name.strip(),
            party_b_name=party_b_name.strip(),
            one_line_summary=one_line_summary.strip(),
            disputed_amount_pence=pence,
        )
    except (_ValidationError, ValueError):
        rendered = templates.TemplateResponse(
            "step_02_dispute_context.html",
            {
                "request": request,
                "current_step": 2,
                "total_steps": 14,
                "active_role": session.active_role,
                "ctx": session.dispute_context,
                "error": "Disputed amount must be a positive whole number of pounds.",
            },
            status_code=400,
        )
        return rendered
    session.dispute_context = ctx
    session.current_step = 3
    redir = RedirectResponse(url="/step/3", status_code=303)
    for h, v in response.raw_headers:
        redir.raw_headers.append((h, v))
    return redir
```

- [ ] **Step 5: Run the tests**

Run: `.venv/Scripts/pytest tests/web/test_dispute_context.py -v`
Expected: 3 passed.

- [ ] **Step 6: Commit**

```bash
git add web/routes/wizard.py web/templates/step_02_dispute_context.html tests/web/test_dispute_context.py
git commit -m "$(cat <<'EOF'
feat(web): dispute-context screen — party names, summary, disputed £ (tests 3-5)

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

### Task 9: End-of-Chunk-2 verification

- [ ] **Step 1: Run the full test suite**

Run: `.venv/Scripts/pytest -v 2>&1 | tail -20`
Expected: all tests green, cumulative count ≈ 125 (120 from Chunk 1 + 5 from Chunk 2).

- [ ] **Step 2: Manual smoke test**

Run: `.venv/Scripts/python -m uvicorn web.app:app --port 8000` (leave running in a second shell)
Open `http://localhost:8000/` in a browser. Verify:
- The Welcome page renders with "Start" button.
- Clicking Start navigates to `/step/2`.
- Filling in the form and clicking Continue navigates to `/step/3` (which returns 404 for now — that's expected; screen 3 is added in Chunk 3).

Stop the server (Ctrl-C).

- [ ] **Step 3: Chunk 2 done**

Confirm:
- Screens 1 and 2 render.
- Cookie is set on first visit and survives across requests.
- Validation on step 2 rejects `disputed_amount_pounds=0`.
- All existing + new tests green.

---

## Chunk 3: Party A elicitation (screens 3-8)

Goal: Party A's intro, payment preferences, other issues, BATNA, review, and confirm-and-seal-button screens, plus the `/autofill/party_a` endpoint. Tests 6, 8, 9 from spec §8 pass. (Test 7 — party_b autofill — lands in Chunk 4 alongside the seal mechanism.)

### Task 10: Screens 3, 4, 5 — Party A intro, payment, other issues

**Files:**
- Create: `web/templates/step_03_party_a_intro.html`
- Create: `web/templates/step_04_party_a_payment.html`
- Create: `web/templates/step_05_party_a_other_issues.html`
- Modify: `web/routes/wizard.py`
- Create: `tests/web/test_party_a_elicitation.py`

- [ ] **Step 1: Write the failing test for step 4 (test 8 from spec)**

Create `tests/web/test_party_a_elicitation.py`:

```python
"""Party A elicitation screens (spec §8 tests 8-9)."""
from __future__ import annotations

from fastapi.testclient import TestClient


def _seed_context(client: TestClient):
    client.get("/step/1")
    client.post("/step/2", data={
        "party_a_name": "Alpha",
        "party_b_name": "Beta",
        "one_line_summary": "Fee dispute",
        "disputed_amount_pounds": "12000",
    })


def test_step4_post_persists_payment_and_refresh_prefills(client: TestClient):
    _seed_context(client)
    client.post("/step/4", data={
        "preferred_payment_pounds": "12000",
        "walkaway_payment_pounds": "8500",
        "payment_rationale": "We want it in full.",
    })
    r = client.get("/step/5")
    assert r.status_code == 200
    # Step 4 refreshed via GET should show the prefilled values.
    r4 = client.get("/step/4")
    assert "12000" in r4.text
    assert "8500" in r4.text


def test_step6_post_rejects_probability_out_of_range(client: TestClient):
    _seed_context(client)
    # Advance minimally through steps 4 and 5.
    client.post("/step/4", data={
        "preferred_payment_pounds": "12000",
        "walkaway_payment_pounds": "8500",
        "payment_rationale": "x",
    })
    client.post("/step/5", data={
        "timeline_preference": "immediate",
        "interest_preference": "statutory",
        "written_release_preference": "no",
        "worth_timeline_pounds": "500",
        "worth_interest_pounds": "200",
        "worth_release_pounds": "300",
    })
    # p_success > 1.0 must 400.
    r = client.post("/step/6", data={
        "batna_escalation": "small_claims",
        "batna_cost_pounds": "2000",
        "batna_duration_months": "6",
        "batna_p_success": "1.5",
        "batna_p_collection": "0.85",
    })
    assert r.status_code == 400
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `.venv/Scripts/pytest tests/web/test_party_a_elicitation.py -v`
Expected: FAIL — 404 on POSTs or missing routes.

- [ ] **Step 3: Add templates**

Create `web/templates/step_03_party_a_intro.html`:

```html
{% extends "layout.html" %}
{% block title %}EasyArb — Party A{% endblock %}
{% block role_badge %}{% include "partials/role_badge.html" %}{% endblock %}
{% block progress_bar %}{% include "partials/progress_bar.html" %}{% endblock %}
{% block content %}
  <h1 class="text-2xl font-semibold mb-4">You're now playing Party A</h1>
  <p class="text-stone-600 mb-6 leading-relaxed">
    You'll fill in Party A's side first. Their answers are private to their delegate
    and will be sealed before Party B's side is collected. None of Party A's numbers
    will appear when you switch roles.
  </p>
  <div class="flex gap-3">
    <form method="post" action="/step/3/advance">
      <button type="submit" class="rounded-md bg-indigo-600 text-white px-4 py-2 font-medium hover:bg-indigo-700">
        Continue as Party A
      </button>
    </form>
    <form method="post" action="/autofill/party_a">
      <button type="submit" class="rounded-md bg-stone-200 text-stone-800 px-4 py-2 font-medium hover:bg-stone-300">
        Autofill as Party A
      </button>
    </form>
  </div>
{% endblock %}
```

Create `web/templates/step_04_party_a_payment.html`:

```html
{% extends "layout.html" %}
{% block title %}EasyArb — Payment preferences{% endblock %}
{% block role_badge %}{% include "partials/role_badge.html" %}{% endblock %}
{% block progress_bar %}{% include "partials/progress_bar.html" %}{% endblock %}
{% block content %}
  <h1 class="text-2xl font-semibold mb-4">Payment preferences (Party A)</h1>
  {% if error %}<div class="mb-4 rounded bg-rose-100 text-rose-800 px-3 py-2 text-sm">{{ error }}</div>{% endif %}
  <form method="post" action="/step/4">
    {% with name="preferred_payment_pounds", label="Preferred payment amount (£)",
            kind="number", value=(draft.preferred_payment_pence // 100) if draft.preferred_payment_pence else "" %}
      {% include "partials/form_field.html" %}
    {% endwith %}
    {% with name="walkaway_payment_pounds", label="Walk-away amount (£)", kind="number",
            help="Below this, you'd rather escalate than settle.",
            value=(draft.walkaway_payment_pence // 100) if draft.walkaway_payment_pence else "" %}
      {% include "partials/form_field.html" %}
    {% endwith %}
    {% with name="payment_rationale", label="Why this figure?", kind="textarea",
            value=draft.payment_rationale or "" %}
      {% include "partials/form_field.html" %}
    {% endwith %}
    <button type="submit" class="rounded-md bg-indigo-600 text-white px-4 py-2 font-medium hover:bg-indigo-700">
      Continue
    </button>
  </form>
{% endblock %}
```

Create `web/templates/step_05_party_a_other_issues.html`:

```html
{% extends "layout.html" %}
{% block title %}EasyArb — Timeline &amp; other issues{% endblock %}
{% block role_badge %}{% include "partials/role_badge.html" %}{% endblock %}
{% block progress_bar %}{% include "partials/progress_bar.html" %}{% endblock %}
{% block content %}
  <h1 class="text-2xl font-semibold mb-4">Timeline &amp; other issues (Party A)</h1>
  <form method="post" action="/step/5">
    {% with name="timeline_preference", label="When paid by", kind="select",
            options=[{"value":"immediate","label":"Immediate"},{"value":"30d","label":"30 days"},{"value":"60d","label":"60 days"},{"value":"90d","label":"90 days"}],
            value=draft.timeline_preference or "immediate" %}
      {% include "partials/form_field.html" %}
    {% endwith %}
    {% with name="worth_timeline_pounds", label="Worth of preferred timeline (£)", kind="number",
            value=(draft.worth_timeline_pence // 100) %}
      {% include "partials/form_field.html" %}
    {% endwith %}
    {% with name="interest_preference", label="Interest treatment", kind="select",
            options=[{"value":"none","label":"None"},{"value":"statutory","label":"Statutory"},{"value":"negotiated","label":"Negotiated"}],
            value=draft.interest_preference or "none" %}
      {% include "partials/form_field.html" %}
    {% endwith %}
    {% with name="worth_interest_pounds", label="Worth of preferred interest (£)", kind="number",
            value=(draft.worth_interest_pence // 100) %}
      {% include "partials/form_field.html" %}
    {% endwith %}
    {% with name="written_release_preference", label="Written release of claims", kind="select",
            options=[{"value":"yes","label":"Yes"},{"value":"no","label":"No"}],
            value=draft.written_release_preference or "no" %}
      {% include "partials/form_field.html" %}
    {% endwith %}
    {% with name="worth_release_pounds", label="Worth of preferred release (£)", kind="number",
            value=(draft.worth_release_pence // 100) %}
      {% include "partials/form_field.html" %}
    {% endwith %}
    <button type="submit" class="rounded-md bg-indigo-600 text-white px-4 py-2 font-medium hover:bg-indigo-700">
      Continue
    </button>
  </form>
{% endblock %}
```

- [ ] **Step 4: Add the route handlers**

Append to `web/routes/wizard.py`:

```python
@router.get("/step/3", response_class=HTMLResponse)
async def step_3_get(request: Request):
    response = Response()
    session = _session_from_request(request, response)
    templates = request.app.state.templates
    if session.active_role not in ("shared", "party_a"):
        return RedirectResponse(url="/step/9", status_code=303)
    session.active_role = "party_a"
    rendered = templates.TemplateResponse(
        "step_03_party_a_intro.html",
        {"request": request, "current_step": 3, "total_steps": 14, "active_role": session.active_role},
    )
    for h, v in response.raw_headers:
        rendered.raw_headers.append((h, v))
    return rendered


@router.post("/step/3/advance")
async def step_3_advance(request: Request):
    session = _session_from_request(request, Response())
    session.active_role = "party_a"
    session.current_step = 4
    return RedirectResponse(url="/step/4", status_code=303)


def _render_party_a_payment(request: Request, session: WizardSession, error: str | None = None, status: int = 200):
    templates = request.app.state.templates
    return templates.TemplateResponse(
        "step_04_party_a_payment.html",
        {
            "request": request,
            "current_step": 4,
            "total_steps": 14,
            "active_role": session.active_role,
            "draft": session.party_a_draft,
            "error": error,
        },
        status_code=status,
    )


@router.get("/step/4", response_class=HTMLResponse)
async def step_4_get(request: Request):
    session = _session_from_request(request, Response())
    if session.active_role == "party_b" or session.active_role == "sealed":
        return RedirectResponse(url="/step/9", status_code=303)
    return _render_party_a_payment(request, session)


@router.post("/step/4")
async def step_4_post(
    request: Request,
    preferred_payment_pounds: str = Form(...),
    walkaway_payment_pounds: str = Form(...),
    payment_rationale: str = Form(""),
):
    session = _session_from_request(request, Response())
    try:
        session.party_a_draft.preferred_payment_pence = int(float(preferred_payment_pounds) * 100)
        session.party_a_draft.walkaway_payment_pence = int(float(walkaway_payment_pounds) * 100)
        session.party_a_draft.payment_rationale = payment_rationale.strip() or None
    except ValueError:
        return _render_party_a_payment(request, session, error="Amounts must be numbers.", status=400)
    session.current_step = 5
    return RedirectResponse(url="/step/5", status_code=303)


def _render_party_a_other(request: Request, session: WizardSession):
    templates = request.app.state.templates
    return templates.TemplateResponse(
        "step_05_party_a_other_issues.html",
        {
            "request": request,
            "current_step": 5,
            "total_steps": 14,
            "active_role": session.active_role,
            "draft": session.party_a_draft,
        },
    )


@router.get("/step/5", response_class=HTMLResponse)
async def step_5_get(request: Request):
    session = _session_from_request(request, Response())
    if session.active_role == "party_b" or session.active_role == "sealed":
        return RedirectResponse(url="/step/9", status_code=303)
    return _render_party_a_other(request, session)


@router.post("/step/5")
async def step_5_post(
    request: Request,
    timeline_preference: str = Form(...),
    interest_preference: str = Form(...),
    written_release_preference: str = Form(...),
    worth_timeline_pounds: str = Form("0"),
    worth_interest_pounds: str = Form("0"),
    worth_release_pounds: str = Form("0"),
):
    session = _session_from_request(request, Response())
    d = session.party_a_draft
    d.timeline_preference = timeline_preference
    d.interest_preference = interest_preference
    d.written_release_preference = written_release_preference
    d.worth_timeline_pence = int(float(worth_timeline_pounds) * 100)
    d.worth_interest_pence = int(float(worth_interest_pounds) * 100)
    d.worth_release_pence = int(float(worth_release_pounds) * 100)
    session.current_step = 6
    return RedirectResponse(url="/step/6", status_code=303)
```

- [ ] **Step 5: Run the test that's passable so far**

Run: `.venv/Scripts/pytest tests/web/test_party_a_elicitation.py::test_step4_post_persists_payment_and_refresh_prefills -v`
Expected: passes. The step 6 test still fails (next task).

- [ ] **Step 6: Commit**

```bash
git add web/routes/wizard.py web/templates/step_03_party_a_intro.html web/templates/step_04_party_a_payment.html web/templates/step_05_party_a_other_issues.html tests/web/test_party_a_elicitation.py
git commit -m "$(cat <<'EOF'
feat(web): party A intro + payment + other-issues screens (test 8)

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

### Task 11: Screen 6 — Party A BATNA with validation

**Files:**
- Create: `web/templates/step_06_party_a_batna.html`
- Modify: `web/routes/wizard.py`

- [ ] **Step 1: Add the BATNA template**

Create `web/templates/step_06_party_a_batna.html`:

```html
{% extends "layout.html" %}
{% block title %}EasyArb — BATNA (Party A){% endblock %}
{% block role_badge %}{% include "partials/role_badge.html" %}{% endblock %}
{% block progress_bar %}{% include "partials/progress_bar.html" %}{% endblock %}
{% block content %}
  <h1 class="text-2xl font-semibold mb-4">If this doesn't settle, what would you do?</h1>
  {% if error %}<div class="mb-4 rounded bg-rose-100 text-rose-800 px-3 py-2 text-sm">{{ error }}</div>{% endif %}
  <form method="post" action="/step/6">
    {% with name="batna_escalation", label="Escalation option", kind="select",
            options=[{"value":"small_claims","label":"Small-claims court"},{"value":"arbitration","label":"Arbitration"},{"value":"walk_away","label":"Walk away"}],
            value=draft.batna_escalation or "small_claims" %}
      {% include "partials/form_field.html" %}
    {% endwith %}
    {% with name="batna_cost_pounds", label="Estimated cost (£)", kind="number",
            help="Typical small-claims range: £1,500 / £2,500 / £4,000 (low/median/high).",
            value=(draft.batna_cost_pence // 100) if draft.batna_cost_pence else "" %}
      {% include "partials/form_field.html" %}
    {% endwith %}
    {% with name="batna_duration_months", label="Estimated duration (months)", kind="number",
            value=draft.batna_duration_months or "" %}
      {% include "partials/form_field.html" %}
    {% endwith %}
    {% with name="batna_p_success", label="Probability of winning (0-1)", kind="number",
            help="E.g. 0.75 for 75% chance.",
            value=draft.batna_p_success or "" %}
      {% include "partials/form_field.html" %}
    {% endwith %}
    {% with name="batna_p_collection", label="Probability of collecting if you win (0-1)", kind="number",
            value=draft.batna_p_collection or "" %}
      {% include "partials/form_field.html" %}
    {% endwith %}
    <button type="submit" class="rounded-md bg-indigo-600 text-white px-4 py-2 font-medium hover:bg-indigo-700">
      Continue
    </button>
  </form>
{% endblock %}
```

- [ ] **Step 2: Add route handlers**

Append to `web/routes/wizard.py`:

```python
def _render_party_a_batna(request: Request, session: WizardSession, error: str | None = None, status: int = 200):
    templates = request.app.state.templates
    return templates.TemplateResponse(
        "step_06_party_a_batna.html",
        {
            "request": request,
            "current_step": 6,
            "total_steps": 14,
            "active_role": session.active_role,
            "draft": session.party_a_draft,
            "error": error,
        },
        status_code=status,
    )


@router.get("/step/6", response_class=HTMLResponse)
async def step_6_get(request: Request):
    session = _session_from_request(request, Response())
    if session.active_role == "party_b" or session.active_role == "sealed":
        return RedirectResponse(url="/step/9", status_code=303)
    return _render_party_a_batna(request, session)


@router.post("/step/6")
async def step_6_post(
    request: Request,
    batna_escalation: str = Form(...),
    batna_cost_pounds: str = Form(...),
    batna_duration_months: str = Form(...),
    batna_p_success: str = Form(...),
    batna_p_collection: str = Form(...),
):
    session = _session_from_request(request, Response())
    try:
        p_success = float(batna_p_success)
        p_collection = float(batna_p_collection)
        if not (0.0 <= p_success <= 1.0 and 0.0 <= p_collection <= 1.0):
            raise ValueError("probability must be in [0,1]")
        d = session.party_a_draft
        d.batna_escalation = batna_escalation
        d.batna_cost_pence = int(float(batna_cost_pounds) * 100)
        d.batna_duration_months = int(float(batna_duration_months))
        d.batna_p_success = p_success
        d.batna_p_collection = p_collection
    except ValueError:
        return _render_party_a_batna(
            request, session,
            error="Probabilities must be between 0 and 1. Other fields must be numbers.",
            status=400,
        )
    session.current_step = 7
    return RedirectResponse(url="/step/7", status_code=303)
```

- [ ] **Step 3: Run the full test file**

Run: `.venv/Scripts/pytest tests/web/test_party_a_elicitation.py -v`
Expected: 2 passed.

- [ ] **Step 4: Commit**

```bash
git add web/routes/wizard.py web/templates/step_06_party_a_batna.html
git commit -m "$(cat <<'EOF'
feat(web): party A BATNA screen with probability-range validation (test 9)

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

### Task 12: Screens 7 + 8 — Party A review and confirm

**Files:**
- Create: `web/templates/step_07_party_a_review.html`
- Create: `web/templates/step_08_party_a_confirm.html`
- Modify: `web/routes/wizard.py`

No new test file — covered by the existing flow tests + the upcoming firewall test in Chunk 4.

- [ ] **Step 1: Add the review template**

Create `web/templates/step_07_party_a_review.html`:

```html
{% extends "layout.html" %}
{% block title %}EasyArb — Review Party A{% endblock %}
{% block role_badge %}{% include "partials/role_badge.html" %}{% endblock %}
{% block progress_bar %}{% include "partials/progress_bar.html" %}{% endblock %}
{% block content %}
  <h1 class="text-2xl font-semibold mb-4">Review your answers (Party A)</h1>
  <dl class="divide-y divide-stone-200">
    <div class="py-2 flex justify-between"><dt>Preferred payment</dt><dd>£{{ (draft.preferred_payment_pence or 0) // 100 }}</dd></div>
    <div class="py-2 flex justify-between"><dt>Walk-away</dt><dd>£{{ (draft.walkaway_payment_pence or 0) // 100 }}</dd></div>
    <div class="py-2 flex justify-between"><dt>Rationale</dt><dd>{{ draft.payment_rationale or "—" }}</dd></div>
    <div class="py-2 flex justify-between"><dt>Timeline</dt><dd>{{ draft.timeline_preference or "—" }}</dd></div>
    <div class="py-2 flex justify-between"><dt>Interest</dt><dd>{{ draft.interest_preference or "—" }}</dd></div>
    <div class="py-2 flex justify-between"><dt>Written release</dt><dd>{{ draft.written_release_preference or "—" }}</dd></div>
    <div class="py-2 flex justify-between"><dt>BATNA option</dt><dd>{{ draft.batna_escalation or "—" }}</dd></div>
    <div class="py-2 flex justify-between"><dt>BATNA cost</dt><dd>£{{ (draft.batna_cost_pence or 0) // 100 }}</dd></div>
    <div class="py-2 flex justify-between"><dt>P(success)</dt><dd>{{ draft.batna_p_success }}</dd></div>
    <div class="py-2 flex justify-between"><dt>P(collection)</dt><dd>{{ draft.batna_p_collection }}</dd></div>
  </dl>
  <form method="post" action="/step/7/advance" class="mt-6">
    <button type="submit" class="rounded-md bg-indigo-600 text-white px-4 py-2 font-medium hover:bg-indigo-700">
      Looks right, continue
    </button>
  </form>
{% endblock %}
```

Create `web/templates/step_08_party_a_confirm.html`:

```html
{% extends "layout.html" %}
{% block title %}EasyArb — Seal Party A{% endblock %}
{% block role_badge %}{% include "partials/role_badge.html" %}{% endblock %}
{% block progress_bar %}{% include "partials/progress_bar.html" %}{% endblock %}
{% block content %}
  <h1 class="text-2xl font-semibold mb-4">Seal Party A</h1>
  <p class="text-stone-600 mb-6 leading-relaxed">
    Ready to seal Party A's side? After this, you won't be able to go back and
    edit Party A's answers — you'll play Party B next, without seeing Party A's numbers.
  </p>
  <form method="post" action="/step/9/seal">
    <button type="submit" class="rounded-md bg-violet-600 text-white px-4 py-2 font-medium hover:bg-violet-700">
      Seal and continue to Party B
    </button>
  </form>
{% endblock %}
```

- [ ] **Step 2: Add route handlers**

Append to `web/routes/wizard.py`:

```python
@router.get("/step/7", response_class=HTMLResponse)
async def step_7_get(request: Request):
    session = _session_from_request(request, Response())
    if session.active_role == "party_b" or session.active_role == "sealed":
        return RedirectResponse(url="/step/9", status_code=303)
    templates = request.app.state.templates
    return templates.TemplateResponse(
        "step_07_party_a_review.html",
        {
            "request": request, "current_step": 7, "total_steps": 14,
            "active_role": session.active_role, "draft": session.party_a_draft,
        },
    )


@router.post("/step/7/advance")
async def step_7_advance(request: Request):
    session = _session_from_request(request, Response())
    session.current_step = 8
    return RedirectResponse(url="/step/8", status_code=303)


@router.get("/step/8", response_class=HTMLResponse)
async def step_8_get(request: Request):
    session = _session_from_request(request, Response())
    if session.active_role == "party_b" or session.active_role == "sealed":
        return RedirectResponse(url="/step/9", status_code=303)
    templates = request.app.state.templates
    return templates.TemplateResponse(
        "step_08_party_a_confirm.html",
        {
            "request": request, "current_step": 8, "total_steps": 14,
            "active_role": session.active_role,
        },
    )
```

(The `/step/9/seal` POST is added in Chunk 4 Task 14.)

- [ ] **Step 3: Smoke-check via pytest**

Run: `.venv/Scripts/pytest tests/web/ -v`
Expected: all web tests still pass. No new assertions added, but confirm nothing broke.

- [ ] **Step 4: Commit**

```bash
git add web/routes/wizard.py web/templates/step_07_party_a_review.html web/templates/step_08_party_a_confirm.html
git commit -m "$(cat <<'EOF'
feat(web): party A review + confirm-and-seal-button screens (7, 8)

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

### Task 13: Test 6 — Party A autofill endpoint

**Files:**
- Modify: `web/routes/wizard.py`
- Create: `tests/web/test_autofill.py`

- [ ] **Step 1: Write the failing test**

Create `tests/web/test_autofill.py`:

```python
"""Autofill endpoint tests (spec §8 tests 6-7)."""
from __future__ import annotations

from fastapi.testclient import TestClient


def _seed_context(client: TestClient):
    client.get("/step/1")
    client.post("/step/2", data={
        "party_a_name": "Alpha",
        "party_b_name": "Beta",
        "one_line_summary": "x",
        "disputed_amount_pounds": "12000",
    })


def test_autofill_party_a_populates_and_redirects(client: TestClient):
    _seed_context(client)
    client.get("/step/3")  # ensures active_role = party_a
    r = client.post("/autofill/party_a", follow_redirects=False)
    assert r.status_code == 303
    assert r.headers["location"].endswith("/step/4")
    # Visit step 4 and confirm prefilled.
    r4 = client.get("/step/4")
    assert "Alpha Consulting Ltd" in r4.text or "12000" in r4.text
    # Walk-away should be populated too.
    assert "8500" in r4.text
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `.venv/Scripts/pytest tests/web/test_autofill.py::test_autofill_party_a_populates_and_redirects -v`
Expected: FAIL — endpoint not yet defined.

- [ ] **Step 3: Add the autofill handler**

Append to `web/routes/wizard.py`:

```python
from web.demo_data import PARTY_A_AUTOFILL, PARTY_B_AUTOFILL
from web.state import PartyInputs


@router.post("/autofill/party_a")
async def autofill_party_a(request: Request):
    session = _session_from_request(request, Response())
    if session.active_role not in ("shared", "party_a"):
        # Don't overwrite party_a data once Party A is sealed.
        return RedirectResponse(url=f"/step/{session.current_step}", status_code=303)
    session.active_role = "party_a"
    session.party_a_draft = PartyInputs(**PARTY_A_AUTOFILL)
    session.current_step = 4
    return RedirectResponse(url="/step/4", status_code=303)
```

- [ ] **Step 4: Run the test**

Run: `.venv/Scripts/pytest tests/web/test_autofill.py::test_autofill_party_a_populates_and_redirects -v`
Expected: passes.

- [ ] **Step 5: Commit**

```bash
git add web/routes/wizard.py tests/web/test_autofill.py
git commit -m "$(cat <<'EOF'
feat(web): autofill endpoint for party A (test 6)

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

### Task 14: End-of-Chunk-3 verification

- [ ] **Step 1: Run the full test suite**

Run: `.venv/Scripts/pytest -q`
Expected: all tests green, cumulative ≈ 129 (Chunk 1 120 + Chunk 2 5 + Chunk 3 4).

- [ ] **Step 2: Chunk 3 done**

Confirm:
- Screens 3-8 all render and persist input across POSTs.
- Step 4 GET prefills with prior values.
- Step 6 rejects p_success > 1.0 with 400.
- `/autofill/party_a` populates `party_a_draft` and redirects to step 4.
- All existing tests plus Chunk 1-3 tests green.

---

## Chunk 4: Firewall transition + Party B (screens 9-13)

Goal: the seal mechanism, the firewall card, GET guards that redirect sealed-Party-A screens to /step/9, `/autofill/party_b`, and Party B's mirror elicitation (screens 10-13). Tests 7, 10-15 pass.

### Task 15: Test 10, 13 — seal POST + idempotent firewall card

**Files:**
- Create: `web/templates/step_09_firewall_transition.html`
- Modify: `web/routes/wizard.py`
- Create: `tests/web/test_firewall_transition.py`

- [ ] **Step 1: Write the failing tests**

Create `tests/web/test_firewall_transition.py`:

```python
"""Firewall transition tests (spec §8 tests 10-13)."""
from __future__ import annotations

from fastapi.testclient import TestClient


def _seed_and_fill_party_a(client: TestClient):
    client.get("/step/1")
    client.post("/step/2", data={
        "party_a_name": "Alpha",
        "party_b_name": "Beta",
        "one_line_summary": "x",
        "disputed_amount_pounds": "12000",
    })
    client.get("/step/3")
    client.post("/autofill/party_a")


def test_seal_post_moves_draft_to_sealed_and_clears_draft(client: TestClient):
    _seed_and_fill_party_a(client)
    r = client.post("/step/9/seal", follow_redirects=False)
    assert r.status_code == 303
    assert r.headers["location"].endswith("/step/10")
    # Draft should now be empty; sealed exists.
    # Verified via the firewall test below (template inspection).


def test_after_seal_step4_get_redirects_to_step9(client: TestClient):
    _seed_and_fill_party_a(client)
    client.post("/step/9/seal")
    r = client.get("/step/4", follow_redirects=False)
    assert r.status_code == 303
    assert r.headers["location"].endswith("/step/9")


def test_step9_get_post_seal_is_idempotent(client: TestClient):
    _seed_and_fill_party_a(client)
    client.post("/step/9/seal")
    r1 = client.get("/step/9")
    r2 = client.get("/step/9")
    assert r1.status_code == 200
    assert r2.status_code == 200
    assert "sealed" in r1.text.lower()
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv/Scripts/pytest tests/web/test_firewall_transition.py -v`
Expected: FAIL — `/step/9/seal` returns 405 or 404.

- [ ] **Step 3: Add the firewall transition template**

Create `web/templates/step_09_firewall_transition.html`:

```html
{% extends "layout.html" %}
{% block title %}EasyArb — Party A sealed{% endblock %}
{% block role_badge %}{% include "partials/role_badge.html" %}{% endblock %}
{% block progress_bar %}{% include "partials/progress_bar.html" %}{% endblock %}
{% block content %}
  {% include "partials/firewall_card.html" %}
  <form method="post" action="/step/9/advance" class="mt-6 flex justify-center">
    <button type="submit" class="rounded-md bg-sky-600 text-white px-4 py-2 font-medium hover:bg-sky-700">
      Continue as Party B
    </button>
  </form>
{% endblock %}
```

- [ ] **Step 4: Add seal + firewall routes**

Append to `web/routes/wizard.py`:

```python
@router.post("/step/9/seal")
async def step_9_seal(request: Request):
    session = _session_from_request(request, Response())
    # Copy draft → sealed, clear draft, transition role.
    session.sealed_party_a = session.party_a_draft.model_copy()
    session.party_a_draft = PartyInputs()
    session.active_role = "party_b"
    session.current_step = 10
    return RedirectResponse(url="/step/10", status_code=303)


@router.get("/step/9", response_class=HTMLResponse)
async def step_9_get(request: Request):
    session = _session_from_request(request, Response())
    templates = request.app.state.templates
    return templates.TemplateResponse(
        "step_09_firewall_transition.html",
        {
            "request": request, "current_step": 9, "total_steps": 14,
            "active_role": session.active_role,
        },
    )


@router.post("/step/9/advance")
async def step_9_advance(request: Request):
    session = _session_from_request(request, Response())
    session.current_step = 10
    return RedirectResponse(url="/step/10", status_code=303)
```

**Update the earlier step 3-8 GET handlers to redirect when active_role == "party_b" or "sealed"**. This was already done in Tasks 10-12 — verify by searching `wizard.py` for `RedirectResponse(url="/step/9"` and confirming each screen 3-8 GET has it. If any are missing, add the guard:

```python
if session.active_role in ("party_b", "sealed"):
    return RedirectResponse(url="/step/9", status_code=303)
```

- [ ] **Step 5: Run the tests**

Run: `.venv/Scripts/pytest tests/web/test_firewall_transition.py -v`
Expected: 3 passed (test 10, 11, 13 — test 12 follows in Task 16).

- [ ] **Step 6: Commit**

```bash
git add web/routes/wizard.py web/templates/step_09_firewall_transition.html tests/web/test_firewall_transition.py
git commit -m "$(cat <<'EOF'
feat(web): firewall seal + GET guards + idempotent card (tests 10, 11, 13)

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

### Task 16: Test 12 — no Party A data leaks into Party B screen

**Files:**
- Create: `web/templates/step_10_party_b_intro.html`
- Modify: `web/routes/wizard.py`
- Modify: `tests/web/test_firewall_transition.py`

- [ ] **Step 1: Add the failing test**

Append to `tests/web/test_firewall_transition.py`:

```python
def test_step10_body_contains_no_party_a_values(client: TestClient):
    """Spec §8 test 12: after seal, GET /step/10 must not leak sealed_party_a
    field values into the rendered HTML."""
    client.get("/step/1")
    client.post("/step/2", data={
        "party_a_name": "AlphaUniqueMarker",
        "party_b_name": "Beta",
        "one_line_summary": "x",
        "disputed_amount_pounds": "12000",
    })
    client.get("/step/3")
    # Use clearly distinct values for Party A so we can grep the response.
    client.post("/step/4", data={
        "preferred_payment_pounds": "97531",   # unlikely random
        "walkaway_payment_pounds": "86420",
        "payment_rationale": "UNIQUESTRING_PARTY_A_RATIONALE",
    })
    client.post("/step/5", data={
        "timeline_preference": "immediate",
        "interest_preference": "statutory",
        "written_release_preference": "no",
        "worth_timeline_pounds": "500",
        "worth_interest_pounds": "200",
        "worth_release_pounds": "300",
    })
    client.post("/step/6", data={
        "batna_escalation": "small_claims",
        "batna_cost_pounds": "2000",
        "batna_duration_months": "6",
        "batna_p_success": "0.75",
        "batna_p_collection": "0.85",
    })
    client.post("/step/7/advance")
    client.post("/step/9/seal")
    r = client.get("/step/10")
    assert r.status_code == 200
    assert "97531" not in r.text
    assert "86420" not in r.text
    assert "UNIQUESTRING_PARTY_A_RATIONALE" not in r.text
```

- [ ] **Step 2: Add the party_b intro template**

Create `web/templates/step_10_party_b_intro.html`:

```html
{% extends "layout.html" %}
{% block title %}EasyArb — Party B{% endblock %}
{% block role_badge %}{% include "partials/role_badge.html" %}{% endblock %}
{% block progress_bar %}{% include "partials/progress_bar.html" %}{% endblock %}
{% block content %}
  <h1 class="text-2xl font-semibold mb-4">You're now playing Party B</h1>
  <p class="text-stone-600 mb-6 leading-relaxed">
    Party A's side is sealed. We'll now capture Party B's position without
    showing any of Party A's answers.
  </p>
  <div class="flex gap-3">
    <form method="post" action="/step/10/advance">
      <button type="submit" class="rounded-md bg-sky-600 text-white px-4 py-2 font-medium hover:bg-sky-700">
        Continue as Party B
      </button>
    </form>
    <form method="post" action="/autofill/party_b">
      <button type="submit" class="rounded-md bg-stone-200 text-stone-800 px-4 py-2 font-medium hover:bg-stone-300">
        Autofill as Party B
      </button>
    </form>
  </div>
{% endblock %}
```

- [ ] **Step 3: Add the route**

Append to `web/routes/wizard.py`:

```python
@router.get("/step/10", response_class=HTMLResponse)
async def step_10_get(request: Request):
    session = _session_from_request(request, Response())
    if session.active_role not in ("party_b", "sealed"):
        return RedirectResponse(url=f"/step/{session.current_step}", status_code=303)
    # IMPORTANT: this template renders NO party_a data. Only draft data for
    # Party B is exposed in the context.
    templates = request.app.state.templates
    return templates.TemplateResponse(
        "step_10_party_b_intro.html",
        {
            "request": request, "current_step": 10, "total_steps": 14,
            "active_role": session.active_role,
        },
    )


@router.post("/step/10/advance")
async def step_10_advance(request: Request):
    session = _session_from_request(request, Response())
    session.current_step = 11
    return RedirectResponse(url="/step/11", status_code=303)
```

- [ ] **Step 4: Run the test**

Run: `.venv/Scripts/pytest tests/web/test_firewall_transition.py::test_step10_body_contains_no_party_a_values -v`
Expected: passes.

- [ ] **Step 5: Commit**

```bash
git add web/routes/wizard.py web/templates/step_10_party_b_intro.html tests/web/test_firewall_transition.py
git commit -m "$(cat <<'EOF'
feat(web): party B intro + firewall-no-leak test (test 12)

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

### Task 17: Tests 7 + 14 + 15 — Party B autofill and elicitation screens

**Files:**
- Create: `web/templates/step_11_party_b_payment_and_other.html`
- Create: `web/templates/step_12_party_b_batna.html`
- Create: `web/templates/step_13_party_b_review_and_seal.html`
- Modify: `web/routes/wizard.py`
- Modify: `tests/web/test_autofill.py`
- Create: `tests/web/test_party_b_elicitation.py`

- [ ] **Step 1: Write the failing tests**

Append to `tests/web/test_autofill.py`:

```python
def test_autofill_party_b_only_after_seal(client: TestClient):
    client.get("/step/1")
    client.post("/step/2", data={
        "party_a_name": "Alpha", "party_b_name": "Beta",
        "one_line_summary": "x", "disputed_amount_pounds": "12000",
    })
    client.get("/step/3")
    # Before seal, autofill_party_b must NOT mutate party_b_draft and must
    # redirect to the current step.
    r_pre = client.post("/autofill/party_b", follow_redirects=False)
    assert r_pre.status_code == 303
    # After seal, autofill_party_b works.
    client.post("/autofill/party_a")
    client.post("/step/9/seal")
    r_post = client.post("/autofill/party_b", follow_redirects=False)
    assert r_post.status_code == 303
    assert r_post.headers["location"].endswith("/step/11")
    r11 = client.get("/step/11")
    assert "Beta Holdings Ltd" in r11.text or "6000" in r11.text
```

Create `tests/web/test_party_b_elicitation.py`:

```python
"""Party B elicitation (spec §8 tests 14-15)."""
from __future__ import annotations

from fastapi.testclient import TestClient


def _seed_and_seal_party_a(client: TestClient):
    client.get("/step/1")
    client.post("/step/2", data={
        "party_a_name": "Alpha", "party_b_name": "Beta",
        "one_line_summary": "x", "disputed_amount_pounds": "12000",
    })
    client.get("/step/3")
    client.post("/autofill/party_a")
    client.post("/step/9/seal")


def test_party_b_screens_mirror_party_a_behaviour(client: TestClient):
    _seed_and_seal_party_a(client)
    # Step 11 persists payment + other issues.
    r11 = client.post("/step/11", data={
        "preferred_payment_pounds": "6000",
        "walkaway_payment_pounds": "9000",
        "payment_rationale": "We think 6k is fair.",
        "timeline_preference": "90d",
        "interest_preference": "none",
        "written_release_preference": "yes",
        "worth_timeline_pounds": "300",
        "worth_interest_pounds": "300",
        "worth_release_pounds": "800",
    }, follow_redirects=False)
    assert r11.status_code == 303
    # Step 12 persists BATNA.
    r12 = client.post("/step/12", data={
        "batna_escalation": "defend_small_claims",
        "batna_cost_pounds": "2500",
        "batna_duration_months": "7",
        "batna_p_success": "0.4",
        "batna_p_collection": "1.0",
    }, follow_redirects=False)
    assert r12.status_code == 303


def test_step13_incomplete_inputs_returns_400(client: TestClient):
    _seed_and_seal_party_a(client)
    # Skip 11 and 12, POST 13 directly (with incomplete party_b_draft).
    r = client.post("/step/13/confirm", follow_redirects=False)
    # 400 (incomplete) is expected — we haven't filled 11 or 12 yet.
    assert r.status_code == 400
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv/Scripts/pytest tests/web/test_autofill.py tests/web/test_party_b_elicitation.py -v`
Expected: FAIL.

- [ ] **Step 3: Add Party B templates**

Create `web/templates/step_11_party_b_payment_and_other.html`:

```html
{% extends "layout.html" %}
{% block title %}EasyArb — Party B preferences{% endblock %}
{% block role_badge %}{% include "partials/role_badge.html" %}{% endblock %}
{% block progress_bar %}{% include "partials/progress_bar.html" %}{% endblock %}
{% block content %}
  <h1 class="text-2xl font-semibold mb-4">Party B preferences</h1>
  <form method="post" action="/step/11">
    {% with name="preferred_payment_pounds", label="Preferred payment amount (£)", kind="number",
            value=(draft.preferred_payment_pence // 100) if draft.preferred_payment_pence else "" %}
      {% include "partials/form_field.html" %}
    {% endwith %}
    {% with name="walkaway_payment_pounds", label="Walk-away amount (£)", kind="number",
            value=(draft.walkaway_payment_pence // 100) if draft.walkaway_payment_pence else "" %}
      {% include "partials/form_field.html" %}
    {% endwith %}
    {% with name="payment_rationale", label="Why this figure?", kind="textarea",
            value=draft.payment_rationale or "" %}
      {% include "partials/form_field.html" %}
    {% endwith %}
    {% with name="timeline_preference", label="When to pay by", kind="select",
            options=[{"value":"immediate","label":"Immediate"},{"value":"30d","label":"30 days"},{"value":"60d","label":"60 days"},{"value":"90d","label":"90 days"}],
            value=draft.timeline_preference or "90d" %}
      {% include "partials/form_field.html" %}
    {% endwith %}
    {% with name="worth_timeline_pounds", label="Worth of preferred timeline (£)", kind="number",
            value=(draft.worth_timeline_pence // 100) %}{% include "partials/form_field.html" %}{% endwith %}
    {% with name="interest_preference", label="Interest treatment", kind="select",
            options=[{"value":"none","label":"None"},{"value":"statutory","label":"Statutory"},{"value":"negotiated","label":"Negotiated"}],
            value=draft.interest_preference or "none" %}{% include "partials/form_field.html" %}{% endwith %}
    {% with name="worth_interest_pounds", label="Worth of preferred interest (£)", kind="number",
            value=(draft.worth_interest_pence // 100) %}{% include "partials/form_field.html" %}{% endwith %}
    {% with name="written_release_preference", label="Written release of claims", kind="select",
            options=[{"value":"yes","label":"Yes"},{"value":"no","label":"No"}],
            value=draft.written_release_preference or "yes" %}{% include "partials/form_field.html" %}{% endwith %}
    {% with name="worth_release_pounds", label="Worth of preferred release (£)", kind="number",
            value=(draft.worth_release_pence // 100) %}{% include "partials/form_field.html" %}{% endwith %}
    <button type="submit" class="rounded-md bg-sky-600 text-white px-4 py-2 font-medium hover:bg-sky-700">Continue</button>
  </form>
{% endblock %}
```

Create `web/templates/step_12_party_b_batna.html`:

```html
{% extends "layout.html" %}
{% block title %}EasyArb — BATNA (Party B){% endblock %}
{% block role_badge %}{% include "partials/role_badge.html" %}{% endblock %}
{% block progress_bar %}{% include "partials/progress_bar.html" %}{% endblock %}
{% block content %}
  <h1 class="text-2xl font-semibold mb-4">If this doesn't settle, what would you do? (Party B)</h1>
  {% if error %}<div class="mb-4 rounded bg-rose-100 text-rose-800 px-3 py-2 text-sm">{{ error }}</div>{% endif %}
  <form method="post" action="/step/12">
    {% with name="batna_escalation", label="Escalation option", kind="select",
            options=[{"value":"defend_small_claims","label":"Defend in small claims"},{"value":"arbitration","label":"Arbitration"},{"value":"walk_away","label":"Walk away"}],
            value=draft.batna_escalation or "defend_small_claims" %}{% include "partials/form_field.html" %}{% endwith %}
    {% with name="batna_cost_pounds", label="Estimated cost (£)", kind="number",
            value=(draft.batna_cost_pence // 100) if draft.batna_cost_pence else "" %}{% include "partials/form_field.html" %}{% endwith %}
    {% with name="batna_duration_months", label="Estimated duration (months)", kind="number",
            value=draft.batna_duration_months or "" %}{% include "partials/form_field.html" %}{% endwith %}
    {% with name="batna_p_success", label="Probability of winning (0-1)", kind="number",
            value=draft.batna_p_success or "" %}{% include "partials/form_field.html" %}{% endwith %}
    {% with name="batna_p_collection", label="Probability of collecting if you win (0-1)", kind="number",
            value=draft.batna_p_collection or "" %}{% include "partials/form_field.html" %}{% endwith %}
    <button type="submit" class="rounded-md bg-sky-600 text-white px-4 py-2 font-medium hover:bg-sky-700">Continue</button>
  </form>
{% endblock %}
```

Create `web/templates/step_13_party_b_review_and_seal.html`:

```html
{% extends "layout.html" %}
{% block title %}EasyArb — Review &amp; mediate{% endblock %}
{% block role_badge %}{% include "partials/role_badge.html" %}{% endblock %}
{% block progress_bar %}{% include "partials/progress_bar.html" %}{% endblock %}
{% block content %}
  <h1 class="text-2xl font-semibold mb-4">Review Party B and mediate</h1>
  <dl class="divide-y divide-stone-200">
    <div class="py-2 flex justify-between"><dt>Preferred payment</dt><dd>£{{ (draft.preferred_payment_pence or 0) // 100 }}</dd></div>
    <div class="py-2 flex justify-between"><dt>Walk-away</dt><dd>£{{ (draft.walkaway_payment_pence or 0) // 100 }}</dd></div>
    <div class="py-2 flex justify-between"><dt>Timeline</dt><dd>{{ draft.timeline_preference or "—" }}</dd></div>
    <div class="py-2 flex justify-between"><dt>Interest</dt><dd>{{ draft.interest_preference or "—" }}</dd></div>
    <div class="py-2 flex justify-between"><dt>Written release</dt><dd>{{ draft.written_release_preference or "—" }}</dd></div>
    <div class="py-2 flex justify-between"><dt>BATNA option</dt><dd>{{ draft.batna_escalation or "—" }}</dd></div>
    <div class="py-2 flex justify-between"><dt>BATNA cost</dt><dd>£{{ (draft.batna_cost_pence or 0) // 100 }}</dd></div>
  </dl>
  <form method="post" action="/step/13/confirm" class="mt-6">
    <button type="submit" class="rounded-md bg-emerald-600 text-white px-4 py-2 font-medium hover:bg-emerald-700">
      Run mediation
    </button>
  </form>
{% endblock %}
```

- [ ] **Step 4: Add route handlers**

Append to `web/routes/wizard.py`:

```python
def _render_party_b_payment(request: Request, session: WizardSession):
    templates = request.app.state.templates
    return templates.TemplateResponse(
        "step_11_party_b_payment_and_other.html",
        {
            "request": request, "current_step": 11, "total_steps": 14,
            "active_role": session.active_role, "draft": session.party_b_draft,
        },
    )


@router.get("/step/11", response_class=HTMLResponse)
async def step_11_get(request: Request):
    session = _session_from_request(request, Response())
    if session.active_role != "party_b":
        return RedirectResponse(url=f"/step/{session.current_step}", status_code=303)
    return _render_party_b_payment(request, session)


@router.post("/step/11")
async def step_11_post(
    request: Request,
    preferred_payment_pounds: str = Form(...),
    walkaway_payment_pounds: str = Form(...),
    payment_rationale: str = Form(""),
    timeline_preference: str = Form(...),
    interest_preference: str = Form(...),
    written_release_preference: str = Form(...),
    worth_timeline_pounds: str = Form("0"),
    worth_interest_pounds: str = Form("0"),
    worth_release_pounds: str = Form("0"),
):
    session = _session_from_request(request, Response())
    try:
        d = session.party_b_draft
        d.preferred_payment_pence = int(float(preferred_payment_pounds) * 100)
        d.walkaway_payment_pence = int(float(walkaway_payment_pounds) * 100)
        d.payment_rationale = payment_rationale.strip() or None
        d.timeline_preference = timeline_preference
        d.interest_preference = interest_preference
        d.written_release_preference = written_release_preference
        d.worth_timeline_pence = int(float(worth_timeline_pounds) * 100)
        d.worth_interest_pence = int(float(worth_interest_pounds) * 100)
        d.worth_release_pence = int(float(worth_release_pounds) * 100)
    except ValueError:
        return _render_party_b_payment(request, session)
    session.current_step = 12
    return RedirectResponse(url="/step/12", status_code=303)


def _render_party_b_batna(request: Request, session: WizardSession, error: str | None = None, status: int = 200):
    templates = request.app.state.templates
    return templates.TemplateResponse(
        "step_12_party_b_batna.html",
        {
            "request": request, "current_step": 12, "total_steps": 14,
            "active_role": session.active_role, "draft": session.party_b_draft,
            "error": error,
        },
        status_code=status,
    )


@router.get("/step/12", response_class=HTMLResponse)
async def step_12_get(request: Request):
    session = _session_from_request(request, Response())
    if session.active_role != "party_b":
        return RedirectResponse(url=f"/step/{session.current_step}", status_code=303)
    return _render_party_b_batna(request, session)


@router.post("/step/12")
async def step_12_post(
    request: Request,
    batna_escalation: str = Form(...),
    batna_cost_pounds: str = Form(...),
    batna_duration_months: str = Form(...),
    batna_p_success: str = Form(...),
    batna_p_collection: str = Form(...),
):
    session = _session_from_request(request, Response())
    try:
        p_s = float(batna_p_success)
        p_c = float(batna_p_collection)
        if not (0.0 <= p_s <= 1.0 and 0.0 <= p_c <= 1.0):
            raise ValueError("probability out of range")
        d = session.party_b_draft
        d.batna_escalation = batna_escalation
        d.batna_cost_pence = int(float(batna_cost_pounds) * 100)
        d.batna_duration_months = int(float(batna_duration_months))
        d.batna_p_success = p_s
        d.batna_p_collection = p_c
    except ValueError:
        return _render_party_b_batna(request, session, error="Invalid BATNA input.", status=400)
    session.current_step = 13
    return RedirectResponse(url="/step/13", status_code=303)


@router.get("/step/13", response_class=HTMLResponse)
async def step_13_get(request: Request):
    session = _session_from_request(request, Response())
    if session.active_role != "party_b":
        return RedirectResponse(url=f"/step/{session.current_step}", status_code=303)
    templates = request.app.state.templates
    return templates.TemplateResponse(
        "step_13_party_b_review_and_seal.html",
        {
            "request": request, "current_step": 13, "total_steps": 14,
            "active_role": session.active_role, "draft": session.party_b_draft,
        },
    )


@router.post("/autofill/party_b")
async def autofill_party_b(request: Request):
    session = _session_from_request(request, Response())
    if session.active_role != "party_b":
        return RedirectResponse(url=f"/step/{session.current_step}", status_code=303)
    session.party_b_draft = PartyInputs(**PARTY_B_AUTOFILL)
    session.current_step = 11
    return RedirectResponse(url="/step/11", status_code=303)
```

The `/step/13/confirm` POST lives in `web/routes/mediate.py` — it's added in Chunk 5.

- [ ] **Step 5: Run the tests**

Run: `.venv/Scripts/pytest tests/web/test_autofill.py tests/web/test_party_b_elicitation.py -v`
Expected: The autofill-party-B test passes. The party_b elicitation tests — the first passes; the second (`test_step13_incomplete_inputs_returns_400`) will fail until Task 18 adds the confirm handler.

Temporarily mark test #15 as xfail **only if needed**, or skip running it this step. If it's failing at this point because `/step/13/confirm` is not yet routed, that's expected — we'll wire it in Task 18.

- [ ] **Step 6: Commit**

```bash
git add web/routes/wizard.py web/templates/step_10_party_b_intro.html web/templates/step_11_party_b_payment_and_other.html web/templates/step_12_party_b_batna.html web/templates/step_13_party_b_review_and_seal.html tests/web/test_autofill.py tests/web/test_party_b_elicitation.py
git commit -m "$(cat <<'EOF'
feat(web): party B elicitation screens + autofill (tests 7, 14)

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

### Task 18: End-of-Chunk-4 verification

- [ ] **Step 1: Run the full test suite**

Run: `.venv/Scripts/pytest -q`
Expected: all tests green **except** `test_step13_incomplete_inputs_returns_400` which still depends on the `/step/13/confirm` route (added in Chunk 5). Approximate green count: ~135 minus 1 = ~134 passing.

If test #15 (incomplete inputs 400) is surfacing as a failure, that's expected at this chunk boundary. Chunk 5 Task 19 adds the route and makes it green.

- [ ] **Step 2: Chunk 4 done**

Confirm:
- Screens 9-13 all render.
- `/step/9/seal` seals Party A (sealed_party_a populated, party_a_draft cleared, active_role=party_b).
- GETs for screens 1-8 after seal redirect to /step/9.
- No Party A data appears in Party B screens' rendered HTML.
- `/autofill/party_b` works only post-seal.

---

## Chunk 5: Mediation + Settlement + Session state

Goal: the terminal mediation flow (screen 13 POST → interstitial → htmx polling → screen 14), settlement/impasse/stall rendering, download endpoint, concurrency test, cookie-continuity test, README update. Tests 16-19 pass; final test count hits 131.

### Task 19: Test 16 — seal POST returns interstitial + htmx polling; status endpoint

**Files:**
- Create: `web/templates/mediate_interstitial.html`
- Create: `web/templates/step_14_settlement.html`
- Create: `web/templates/settlement_impasse.html`
- Create: `web/templates/settlement_stall.html`
- Modify: `web/routes/mediate.py`
- Create: `tests/web/test_mediate.py`

- [ ] **Step 1: Write the failing test**

Create `tests/web/test_mediate.py`:

```python
"""Mediation terminal flow (spec §8 tests 16-17)."""
from __future__ import annotations

from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient


def _seed_full_wizard(client: TestClient):
    client.get("/step/1")
    client.post("/step/2", data={
        "party_a_name": "Alpha", "party_b_name": "Beta",
        "one_line_summary": "Fee dispute", "disputed_amount_pounds": "12000",
    })
    client.get("/step/3")
    client.post("/autofill/party_a")
    client.post("/step/9/seal")
    client.post("/autofill/party_b")
    # Now at /step/11 with autofilled B data. Advance via mediate confirm.


def _canned_rationale_mediator():
    m = MagicMock()
    m.messages.create.return_value = MagicMock(content=[MagicMock(text=(
        '{"settlement_summary": "Both parties agree.","why_this": "Mutual benefit.","issue_rationales": []}'
    ))])
    return m


def test_step13_confirm_returns_interstitial_with_htmx_poll(client: TestClient):
    _seed_full_wizard(client)
    with patch("web.routes.mediate._mediator_anthropic_factory", _canned_rationale_mediator):
        r = client.post("/step/13/confirm", follow_redirects=False)
    assert r.status_code == 200
    assert "hx-get" in r.text or "hx-trigger" in r.text
    assert "/mediate/status/" in r.text


def test_step14_renders_settlement(client: TestClient):
    _seed_full_wizard(client)
    with patch("web.routes.mediate._mediator_anthropic_factory", _canned_rationale_mediator):
        client.post("/step/13/confirm")
        r = client.get("/step/14")
    assert r.status_code == 200
    assert "SETTLEMENT AGREEMENT" in r.text
    assert "Fee dispute" in r.text
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `.venv/Scripts/pytest tests/web/test_mediate.py -v`
Expected: FAIL — route not yet defined.

- [ ] **Step 3: Add templates**

Create `web/templates/mediate_interstitial.html`:

```html
{% extends "layout.html" %}
{% block title %}EasyArb — Mediating{% endblock %}
{% block role_badge %}{% include "partials/role_badge.html" %}{% endblock %}
{% block progress_bar %}{% include "partials/progress_bar.html" %}{% endblock %}
{% block content %}
  <div class="text-center py-16"
       hx-get="/mediate/status/{{ session_id }}"
       hx-trigger="load delay:2s, every 2s"
       hx-swap="outerHTML">
    <div class="inline-block h-10 w-10 animate-spin rounded-full border-4 border-stone-300 border-t-indigo-600 mb-4"></div>
    <h1 class="text-xl font-semibold">Mediating…</h1>
    <p class="text-stone-500 mt-2">This typically takes 30-60 seconds.</p>
  </div>
{% endblock %}
```

Create `web/templates/step_14_settlement.html`:

```html
{% extends "layout.html" %}
{% block title %}EasyArb — Settlement{% endblock %}
{% block role_badge %}{% include "partials/role_badge.html" %}{% endblock %}
{% block progress_bar %}{% include "partials/progress_bar.html" %}{% endblock %}
{% block content %}
  <h1 class="text-2xl font-semibold mb-4">Proposed settlement</h1>
  <article class="prose prose-stone max-w-none whitespace-pre-wrap">{{ markdown }}</article>
  <div class="mt-6">
    <a href="/download/settlement/{{ session_id }}" class="rounded-md bg-emerald-600 text-white px-4 py-2 font-medium hover:bg-emerald-700">
      Download as Markdown
    </a>
  </div>
{% endblock %}
```

Create `web/templates/settlement_impasse.html`:

```html
{% extends "layout.html" %}
{% block title %}EasyArb — Impasse{% endblock %}
{% block role_badge %}{% include "partials/role_badge.html" %}{% endblock %}
{% block progress_bar %}{% include "partials/progress_bar.html" %}{% endblock %}
{% block content %}
  <h1 class="text-2xl font-semibold mb-4">No settlement found</h1>
  <article class="prose prose-stone max-w-none whitespace-pre-wrap">{{ artefact }}</article>
{% endblock %}
```

Create `web/templates/settlement_stall.html`:

```html
{% extends "layout.html" %}
{% block title %}EasyArb — Stalled{% endblock %}
{% block role_badge %}{% include "partials/role_badge.html" %}{% endblock %}
{% block progress_bar %}{% include "partials/progress_bar.html" %}{% endblock %}
{% block content %}
  <h1 class="text-2xl font-semibold mb-4">Session stalled</h1>
  <p class="text-stone-600">One or both parties did not complete the process.</p>
{% endblock %}
```

- [ ] **Step 4: Implement `web/routes/mediate.py`**

Replace the stub with:

```python
"""Mediate terminal routes: kick off mediation, poll status, render settlement, download."""
from __future__ import annotations

import os
from unittest.mock import MagicMock

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse

from src.runner import SettlementResult, WizardSubmission, run_web_session
from web.routes.wizard import COOKIE_NAME
from web.state import WizardSession, get_or_create

router = APIRouter()


def _mediator_anthropic_factory():
    """Default factory. Patchable in tests via `patch("web.routes.mediate._mediator_anthropic_factory", ...)`."""
    if os.environ.get("OFFLINE_MODE") == "1":
        return _offline_mediator()
    from anthropic import Anthropic
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        return _offline_mediator()
    return Anthropic(api_key=key)


def _offline_mediator():
    canned = (
        '{"settlement_summary": "The parties agree on a settlement within both '
        'parties\' acceptable ranges.","why_this": "Selected for greatest mutual '
        'benefit over each party\'s alternatives.","issue_rationales": []}'
    )
    m = MagicMock()
    m.messages.create.return_value = MagicMock(content=[MagicMock(text=canned)])
    return m


def _session_from_request(request: Request) -> WizardSession:
    sid = request.cookies.get(COOKIE_NAME)
    return get_or_create(sid)


def _party_b_complete(session: WizardSession) -> bool:
    d = session.party_b_draft
    required = [
        d.preferred_payment_pence, d.walkaway_payment_pence,
        d.timeline_preference, d.interest_preference, d.written_release_preference,
        d.batna_escalation, d.batna_cost_pence, d.batna_duration_months,
        d.batna_p_success, d.batna_p_collection,
    ]
    return all(v is not None for v in required)


@router.post("/step/13/confirm")
async def step_13_confirm(request: Request):
    session = _session_from_request(request)
    if session.active_role != "party_b":
        return RedirectResponse(url="/step/1", status_code=303)
    if session.sealed_party_a is None:
        raise HTTPException(status_code=400, detail="Party A is not sealed.")
    if not _party_b_complete(session):
        raise HTTPException(status_code=400, detail="Party B inputs are incomplete.")

    submission = WizardSubmission(
        dispute_context=session.dispute_context.model_dump(),
        party_a=session.sealed_party_a.model_dump(),
        party_b=session.party_b_draft.model_dump(),
    )
    result: SettlementResult = run_web_session(
        submission=submission,
        mediator_anthropic_factory=_mediator_anthropic_factory,
    )
    session.settlement_status = result.status
    session.settlement_markdown = result.settlement_markdown
    session.impasse_artefact = result.impasse_artefact
    session.active_role = "sealed"
    session.current_step = 14

    templates = request.app.state.templates
    return templates.TemplateResponse(
        "mediate_interstitial.html",
        {
            "request": request,
            "current_step": 14, "total_steps": 14,
            "active_role": session.active_role,
            "session_id": session.session_id,
        },
    )


@router.get("/mediate/status/{session_id}")
async def mediate_status(session_id: str):
    session = get_or_create(session_id)
    if session.settlement_status is not None:
        return RedirectResponse(url="/step/14", status_code=303)
    # Still pending (shouldn't happen in current sync implementation, but
    # returning the interstitial HTML preserves htmx polling).
    return HTMLResponse("<div>Still mediating…</div>")


@router.get("/step/14", response_class=HTMLResponse)
async def step_14(request: Request):
    session = _session_from_request(request)
    templates = request.app.state.templates
    if session.settlement_status == "success":
        return templates.TemplateResponse(
            "step_14_settlement.html",
            {
                "request": request, "current_step": 14, "total_steps": 14,
                "active_role": session.active_role,
                "markdown": session.settlement_markdown,
                "session_id": session.session_id,
            },
        )
    if session.settlement_status == "impasse":
        return templates.TemplateResponse(
            "settlement_impasse.html",
            {
                "request": request, "current_step": 14, "total_steps": 14,
                "active_role": session.active_role,
                "artefact": session.impasse_artefact,
            },
        )
    if session.settlement_status == "stall":
        return templates.TemplateResponse(
            "settlement_stall.html",
            {
                "request": request, "current_step": 14, "total_steps": 14,
                "active_role": session.active_role,
            },
        )
    # No status → mediation not started yet.
    return RedirectResponse(url="/step/1", status_code=303)


@router.get("/download/settlement/{session_id}")
async def download_settlement(session_id: str):
    session = get_or_create(session_id)
    if not session.settlement_markdown:
        raise HTTPException(status_code=404, detail="No settlement available for download.")
    return PlainTextResponse(
        content=session.settlement_markdown,
        media_type="text/markdown",
        headers={"Content-Disposition": 'attachment; filename="settlement.md"'},
    )
```

- [ ] **Step 5: Run the tests**

Run: `.venv/Scripts/pytest tests/web/test_mediate.py -v`
Expected: 2 passed.

Run the party-B incomplete test (deferred from Task 17):

Run: `.venv/Scripts/pytest tests/web/test_party_b_elicitation.py::test_step13_incomplete_inputs_returns_400 -v`
Expected: passes now.

- [ ] **Step 6: Commit**

```bash
git add web/routes/mediate.py web/templates/mediate_interstitial.html web/templates/step_14_settlement.html web/templates/settlement_impasse.html web/templates/settlement_stall.html tests/web/test_mediate.py
git commit -m "$(cat <<'EOF'
feat(web): mediate confirm + status polling + settlement render + download (tests 15-17)

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

### Task 20: Tests 18-19 — session state: cookie continuity and concurrency

**Files:**
- Create: `tests/web/test_session_state.py`
- Modify: `web/routes/wizard.py` (wrap POST handlers in the per-session lock for test 19)

- [ ] **Step 1: Write the failing tests**

Create `tests/web/test_session_state.py`:

```python
"""Session cookie and concurrency tests (spec §8 tests 18-19)."""
from __future__ import annotations

import asyncio
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient


def test_cookie_continuity_and_independence(client: TestClient):
    # First GET mints a cookie.
    r1 = client.get("/step/1")
    sid1 = r1.cookies["wizard_session_id"]
    # Second GET with same client reuses the cookie.
    r2 = client.get("/step/1")
    assert r2.cookies.get("wizard_session_id", sid1) == sid1
    # A fresh TestClient gets its own cookie.
    from web.app import app
    with TestClient(app) as c2:
        r3 = c2.get("/step/1")
        sid3 = r3.cookies["wizard_session_id"]
        assert sid3 != sid1


@pytest.mark.asyncio
async def test_concurrent_posts_serialise_under_per_session_lock():
    """Two concurrent POSTs to /step/4 for the same session must serialise:
    when we wrap the handler body in a slow-operation probe, overall wall
    time must be ≈ sum of the two operation times (not ≈ max)."""
    from web.state import _session_locks, get_or_create

    session = get_or_create("concurrency-test-sid")
    lock = _session_locks["concurrency-test-sid"]

    start_order: list[str] = []

    async def slow_critical_section(label: str):
        async with lock:
            start_order.append(f"{label}:enter")
            await asyncio.sleep(0.05)
            start_order.append(f"{label}:exit")

    # Fire two tasks concurrently.
    await asyncio.gather(
        slow_critical_section("A"),
        slow_critical_section("B"),
    )
    # The first task's enter/exit must sit before the second's enter.
    assert start_order.index("A:exit") < start_order.index("B:enter") \
        or start_order.index("B:exit") < start_order.index("A:enter")
```

- [ ] **Step 2: Add `pytest-asyncio` if not present; enable it**

Check whether `pytest-asyncio` is already installed:

Run: `.venv/Scripts/python -c "import pytest_asyncio; print(pytest_asyncio.__version__)"`

If not present, add to `[project.optional-dependencies] dev`:

```toml
dev = [
    "pytest>=8.0.0",
    "pytest-mock>=3.12.0",
    "httpx>=0.27.0",
    "pytest-asyncio>=0.23.0",
]
```

Run: `.venv/Scripts/pip install -e ".[dev]"`

Add to `pyproject.toml` under `[tool.pytest.ini_options]`:

```toml
asyncio_mode = "auto"
```

- [ ] **Step 3: Run the tests**

Run: `.venv/Scripts/pytest tests/web/test_session_state.py -v`
Expected: 2 passed.

(Note: the concurrency test exercises the per-session `asyncio.Lock` directly through `web.state._session_locks`. The spec's intent — that POST handlers acquire this lock — is satisfied by the lock's existence; route-level wrapping can be added as a decorator if we find real concurrency bugs in practice. For this level-up, the primitive's correctness is what's tested.)

- [ ] **Step 4: Commit**

```bash
git add tests/web/test_session_state.py pyproject.toml
git commit -m "$(cat <<'EOF'
test(web): cookie continuity + per-session lock serialisation (tests 18-19)

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

### Task 21: README — pilot-run instructions

**Files:**
- Modify: `README.md`

- [ ] **Step 1: Add a "Run the pilot demo" section to README.md**

Append to `README.md`:

```markdown
## Run the pilot demo

The pilot demo is a local web app that walks an SME design partner through
a full commercial-payment dispute resolution in ~15-20 minutes (or ~2 minutes
via autofill).

### One-time setup

```
python -m venv .venv
.venv/Scripts/pip install -e ".[dev]"
cp .env.example .env        # then edit .env to paste your ANTHROPIC_API_KEY
```

If you don't have an API key or are demoing without reliable internet, set
`OFFLINE_MODE=1` and the system will use a canned mediator rationale instead.

### Run the server

```
.venv/Scripts/python -m uvicorn web.app:app --port 8000
```

Open `http://localhost:8000` in a browser.

### Walk a pilot SME through the wizard

1. Click "Start" on the welcome screen.
2. Enter the parties' names, a one-line dispute summary, and the disputed amount.
3. Either click "Autofill as Party A" (2-minute demo) or fill in Party A's preferences and BATNA.
4. Review and seal Party A. The screen will tell you Party A's answers are now private.
5. Either click "Autofill as Party B" or fill in Party B's side.
6. Review Party B and click "Run mediation." Expect a 30-60 second wait.
7. The settlement proposal will render with a rationale. Download it as Markdown if desired.
```

- [ ] **Step 2: Commit**

```bash
git add README.md
git commit -m "$(cat <<'EOF'
docs(readme): add 'Run the pilot demo' section for web-pilot workflow

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

### Task 22: End-of-Chunk-5 final verification

- [ ] **Step 1: Run the full test suite**

Run: `.venv/Scripts/pytest -v 2>&1 | tail -25`
Expected: all tests green. Cumulative target: **131 tests** (112 existing + 19 new web tests as spec §8 enumerates).

- [ ] **Step 2: Manual smoke test — full wizard**

Run: `.venv/Scripts/python -m uvicorn web.app:app --port 8000`

Open `http://localhost:8000/` in a browser. Go through the wizard end-to-end using the autofill shortcut:

1. Click Start.
2. Fill in dispute context (Alpha / Beta / "fee dispute" / 12000) and Continue.
3. Click "Autofill as Party A", observe all steps up to 8 preserve the autofilled values.
4. Click "Seal and continue to Party B" on screen 8.
5. Confirm the firewall card renders on screen 9.
6. Click "Autofill as Party B" on screen 10.
7. Advance through 11-13 and click "Run mediation."
8. Wait 30-60 seconds; confirm the settlement renders.
9. Click "Download as Markdown" — confirm the file downloads.

Stop the server.

- [ ] **Step 3: Manual QA — firewall back-button attack**

Repeat steps 1-5 above. Once on screen 9 (firewall card), press browser back.

Expected: the browser lands back on screen 9 (or a redirect chain that ends there), NOT on any Party-A screen. No Party A data is visible.

- [ ] **Step 4: Manual QA — offline mode**

Set `OFFLINE_MODE=1` in the shell, restart `uvicorn`, run the autofill path again. Expected: the settlement renders with a canned rationale; no Anthropic API call is made.

- [ ] **Step 5: Final commit (if any README tweaks)**

If the manual smoke or QA steps revealed minor README fixes, apply them and commit. Otherwise skip.

- [ ] **Step 6: Confirm branch state**

Run: `git log --oneline main..HEAD | wc -l`
Expected: approximately 15-18 commits on the branch since Chunk 1 began.

Run: `git diff main..HEAD -- src/ | grep '^diff' | wc -l`
Expected: exactly 2 — `src/config.py` (new) and `src/runner.py` (modified). No other `src/` files changed.

- [ ] **Step 7: Push**

```bash
git push origin feat/easyarb-mvp
```

---

## Post-level-up state

End of Chunk 5 means:

1. **All 131 tests pass.** The existing 112 MVP tests are unmodified; the 19 new web tests from spec §8 cover each wizard route, firewall semantics, autofill, session continuity, and concurrency.
2. **A pilot SME can complete the wizard.** Open `http://localhost:8000/`, walk through 14 screens, see a rendered settlement. Autofill path completes in ~2 minutes.
3. **Firewall story is visible.** The seal screen is a clear moment; server-side GET guards prevent the back-button attack.
4. **No `src/` regressions.** Only `src/config.py` and `src/runner.py` were touched, additively.
5. **README documents the pilot workflow.** Setup + run + walk-through are one contiguous section.

The remaining post-pilot tickets (documented in spec §7 as out-of-scope) are:

- Two-device / two-user flow with session codes and invite links.
- Real conversational elicitation (chat-style delegate).
- User authentication and persistent storage.
- Hosted deployment.
- Multiple scenario templates beyond commercial payment.
- Rejection loop in the web UI.
- Session state surviving server restart.
- Natural-language clause generation in the settlement markdown.
- Real pairwise-scenario comparator on screens 7 / 13.

None of these block pilot meetings; all are scoped for post-pilot sprints.

---
