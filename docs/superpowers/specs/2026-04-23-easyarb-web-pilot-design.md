# EasyArb Web Pilot — Level-Up Design

**Status:** Design document for the "level-up" from CLI single-scenario demo to a local browser-based pilot the team can put in front of non-tech-savvy SME design partners.

**Relationship to prior specs:**

- `SPEC.md` v1.0 (23 April 2026) — the primary architecture spec. Unchanged by this level-up.
- `docs/superpowers/specs/2026-04-23-easyarb-design.md` — the MVP design addendum (D1–D8). Also unchanged; this document extends the presentation layer only.
- `docs/superpowers/plans/2026-04-23-easyarb-mvp.md` — the implementation plan that produced the current CLI MVP.

**Scope:** the customer-facing presentation layer and the small changes to `runner.py` needed to parameterise the scenario. No changes to the architectural or cryptographic/correctness-critical core.

**Authoritative where it conflicts:** this document is authoritative for the web presentation layer only.

---

## 1. Why this document exists

The current MVP (branch `feat/easyarb-mvp`, HEAD `fe3d4fa`) is a working CLI demonstrator of the hybrid LLM-plus-classical architecture. 112 tests pass; the SME payment scenario runs end-to-end and produces a settlement markdown.

The gap: a non-tech-savvy SME design partner cannot reasonably "have a go" with the current build. To evaluate product-market fit with pilot SMEs (primary target), plus occasionally demo to academics and investors (secondary), the project needs a **local browser-based wizard** they can walk through with or without narration.

This document specifies that wizard, its integration with the existing mediator, and the minimum changes required.

---

## 2. Six foundational decisions

Made during brainstorming (2026-04-23). Each is "rule, then rationale."

### D-web-1. Primary audience: pilot SMEs (C); secondary: academics/investors (A/B)

The design-partner SME sitting at a laptop is the primary user. They will enter their own figures and expect the output to resemble real commercial advice. Secondary audiences (academic curiosity, investor walkthroughs) are served by the same flow plus an autofill shortcut.

**Rationale:** the product-market-fit signal comes from real SMEs engaging with their own disputes. A/B viewers are happy to watch C's experience.

### D-web-2. Delivery mode: single-machine, sequential Party A → Party B; two-device deferred

For this level-up, both parties are role-played by one person on one laptop in a single browser session. The existing two-device architecture (per-role session files, firewall access controls) is preserved but not surfaced in the UI. Two-device invite flow is explicit future work.

**Rationale:** pilot SMEs often won't bring their counterparty to the first meeting. Building two-device support now would burn weeks on a flow pilots would rarely exercise. The architecture already supports it — the UI just doesn't.

### D-web-3. UI shape: local FastAPI web app, server-rendered Jinja + htmx, Tailwind CDN

A local-running FastAPI app renders server-side HTML templates. htmx provides step transitions, autofill population, and progress updates without a JS build chain. Tailwind is loaded via CDN for polish.

**Rationale:**
- Non-tech SMEs expect "a website." The browser-first shape crosses that expectation.
- Python-only footprint means the `.venv` installed for the CLI extends directly; `pytest` still runs everything.
- No `npm`, no webpack, no `node_modules`. `pip install -e ".[dev]"` remains the single setup step.
- The `frontend-design` skill can be applied to templates in the implementation phase for polish.
- React/Next.js over-invests for this pilot. If the project later moves to a hosted multi-user product, migration is straightforward because routes are HTTP-first.

### D-web-4. Elicitation style: hybrid wizard with free-text moments

Wizard form fields capture numeric and categorical inputs (disputed amount, issue preferences, BATNA parameters). Free-text inputs are reserved for three places where they add real value: the one-line dispute summary, the "why this amount" explanation, and the rejection-reason text (the last is post-MVP for the web UI but included in future shape).

**Rationale:** non-tech SMEs freeze at blank text boxes; guided forms are low-friction. The LLM is still load-bearing for rationale generation and — in a future iteration — for turning free-text rejection reasons into utility updates. Pure conversational mode (what the spec describes in §5) is harder to demo reliably and slower; defer until pilots prove the concept.

### D-web-5. Scenario scope: parameterised commercial-payment template

The wizard starts by collecting the parties' names, a one-line dispute summary, and the disputed amount. These feed into the existing scenario structure with scaled ranges. The fixed four-issue structure (payment_amount, payment_timeline, interest, written_release) is preserved. Multi-scenario templates (employment, service quality) are out of scope for this level-up.

**Rationale:** most pilot-SME disputes will have a payment component. Parameterising the amount and party names covers the vast majority of inbound cases. Broader scenario templates require rewriting issue-space setup, validation rules, and persona prompts; that is weeks of work for diminishing returns during pilot.

### D-web-6. Party handoff: visible firewall transition + autofill shortcut

When Party A's elicitation completes, a dedicated one-way screen shows "Party A sealed — you will now play Party B." Party A's values disappear from the screen; the Party B wizard starts clean. An autofill button is available on the two role-intro screens (3 and 10) only, loading the canonical SME scenario's persona data for a ~2-minute walkthrough.

**Rationale:**
- The architecture's central commitment is the information firewall (SPEC §2.1, §6, addendum D4). A visible "seal and reset" transition makes this commitment tangible rather than abstract.
- Split-pane or continuous-session alternatives destroy the firewall narrative. Visible separation earns the architecture story.
- Autofill serves A/B viewers and team-internal demos without making pilots bypass the real flow.

---

## 3. Wizard flow — 14 screens in 5 stages

Target duration: **15-20 minutes** with real input, **~2 minutes** via autofill.

### Stage 1 — Intro & shared context (screens 1-3)

1. **Welcome.** One-page explanation of what EasyArb is and what the next 15 minutes will look like. Single "Start" CTA.
2. **About your dispute.** Four fields: Party A name, Party B name, one-line dispute summary, disputed £ amount. Validation: amount > 0, all fields non-empty.
3. **Who are you right now? (Party A intro).** Role-switch screen: "You'll fill in Party A's side first. Their answers are private to their delegate and will be sealed before Party B's side is collected." Contains the **[Autofill as Party A]** button.

### Stage 2 — Party A elicitation (screens 4-8)

4. **Payment preferences.** Preferred amount (slider 0 → disputed amount). Walk-away amount. Free-text "why this figure" (short, ~200 chars).
5. **Timeline & other issues.** Radio choices for payment timeline, interest treatment, and written release. Each has a small £-worth slider ("what would this concession be worth to you?").
6. **BATNA.** What would you do if this doesn't settle? (small-claims / arbitration / walk away). Cost estimate, duration (months), probability of success, probability of collection. Each has an "I don't know" helper that offers **hard-coded typical ranges** from `web/demo_data.py::BATNA_TYPICAL_RANGES` (e.g., small-claims cost: £1500 low / £2500 median / £4000 high). Not LLM-generated; kept static for demo determinism.
7. **Review your answers.** Summary card of all Party A's answers with inline Edit buttons per section (jump back to the relevant step). No LLM-generated pairwise comparisons for this level-up — the full sanity-pair comparator is a post-pilot ticket. See §4.6 for why.
8. **Confirm & seal Party A.** Summary card with all Party A's answers. Single CTA "Seal Party A and continue to Party B."

### Stage 3 — Firewall transition (screen 9)

9. **Party A sealed.** Full-card screen with a lock icon and the message: "Party A's answers are now private to their delegate. You will now play Party B. Their submission will be collected fresh — none of Party A's numbers will appear." Back button is disabled on this screen — the transition is one-way by design.

### Stage 4 — Party B elicitation (screens 10-13)

10. **Party B intro.** Role-switch screen for Party B, with the **[Autofill as Party B]** button.
11. **Payment & other issues.** Mirror of screens 4-5 combined.
12. **BATNA.** Mirror of screen 6.
13. **Review Party B's answers & run mediation.** Mirror of screens 7-8 for Party B, collapsed. CTA: "Run mediation." (POST triggers the async-polling mediate flow described in §4.5.)

### Stage 5 — Mediate & reveal (screen 14)

14. **Settlement.** The settlement markdown rendered inline with a "Why this settlement" rationale block at the top. Download as markdown button. In impasse or stall cases, the SPEC §11 artefacts render in place instead. For the pilot, there is no rejection UI — the mediator's rejection-loop support exists at the Python layer but is not surfaced on the web.

### UI affordances across all screens

- Persistent top progress bar showing current stage.
- Back button on every screen except screen 9 (firewall transition).
- A small "role badge" (Party A / Party B / Shared) in the top-right indicating current perspective.
- Every numeric input has visible validation errors inline.

---

## 4. Session and firewall contracts (authoritative)

The reviewer flagged three areas where prose was softer than implementation rules need. These are the authoritative contracts.

### 4.1 `WizardSession` model

One `WizardSession` per browser cookie, stored in a process-local dict keyed by `session_id` (a UUID4 set in an `HttpOnly` `SameSite=Lax` cookie).

```python
# web/state.py
from pydantic import BaseModel, ConfigDict, Field

class PartyInputs(BaseModel):
    model_config = ConfigDict(frozen=False)
    party_name: str | None = None
    preferred_payment_pence: int | None = None
    walkaway_payment_pence: int | None = None
    payment_rationale: str | None = None          # free-text "why this figure"
    timeline_preference: str | None = None        # "immediate" | "30d" | ...
    interest_preference: str | None = None
    written_release_preference: str | None = None
    worth_timeline_pence: int = 0
    worth_interest_pence: int = 0
    worth_release_pence: int = 0
    batna_escalation: str | None = None           # "small_claims" | "arbitration" | "walk_away"
    batna_cost_pence: int | None = None
    batna_duration_months: int | None = None
    batna_p_success: float | None = None
    batna_p_collection: float | None = None

class DisputeContext(BaseModel):
    party_a_name: str
    party_b_name: str
    one_line_summary: str
    disputed_amount_pence: int = Field(ge=1)

class WizardSession(BaseModel):
    # All fields are Pydantic-native, so arbitrary_types_allowed is NOT needed.
    # The per-session asyncio.Lock lives in a sidecar dict
    # `web.state._session_locks: dict[str, asyncio.Lock]`, NOT on this model —
    # that keeps the model cleanly serialisable for future SQLite persistence.
    session_id: str
    current_step: int = 1
    active_role: str = "shared"                   # "shared" | "party_a" | "party_b" | "sealed"
    dispute_context: DisputeContext | None = None
    party_a_draft: PartyInputs = Field(default_factory=PartyInputs)
    party_b_draft: PartyInputs = Field(default_factory=PartyInputs)
    sealed_party_a: PartyInputs | None = None     # populated when sealing; once set, party_a_draft is cleared
    settlement_markdown: str | None = None        # populated after mediate
    settlement_status: str | None = None          # "success" | "impasse" | "stall"
```

### 4.2 Concurrency rules

- **One session per cookie; one writer at a time.** POST handlers acquire a per-session `asyncio.Lock` before mutation. Concurrent POSTs to the same session serialise; last committed write wins.
- **Multi-tab:** multiple tabs share the same cookie and the same session. Both see the same state. Explicitly acceptable for a pilot — the SME will not usefully split their own dispute across tabs, and cross-tab contamination is indistinguishable from single-tab refreshes.
- **No cookie / cleared cookie:** GET any URL returns a fresh session, creates a new cookie, redirects to `/step/1`.
- **Server restart:** all sessions lost. Not in scope to persist. An explicit warning banner appears on `/step/1` if `OFFLINE_MODE=1` mentioning "don't restart the server mid-wizard."

### 4.3 Firewall enforcement (authoritative)

The firewall is enforced at the **server-side GET guard + seal semantics** level, not by hiding buttons:

**Before screen 9 (`active_role in {"shared","party_a"}`):**
- `sealed_party_a is None`.
- `party_a_draft` is the user-visible Party A data (filled in screens 4-8).
- Party B screens (10-13) are forbidden: any GET returns 303 to `/step/{current_step}`.

**During screen 9 POST:**
1. Copy `party_a_draft` to `sealed_party_a`.
2. Clear `party_a_draft` to an empty `PartyInputs()`.
3. Set `active_role = "party_b"`.
4. Set `current_step = 10`.

**After screen 9 (`active_role == "party_b"`):**
- `sealed_party_a` holds the sealed data. No template rendered for screens 10-13 reads `sealed_party_a`.
- GETs for screens 1-8 return a 303 to `/step/9` (sealed — you cannot revisit Party A's elicitation). This defeats the browser-back attack the reviewer flagged.
- GET for screen 9 re-renders the transition card (idempotent).
- Only the mediate-handler (screen 13 POST → 14 render) reads `sealed_party_a` and `party_b_draft` together to build the mediator inputs.

**After mediation (`active_role == "sealed"`):**
- The settlement is rendered; the full session (including `sealed_party_a` and `party_b_draft`) is read-only. No further mutation possible through any route.

**Test contract:** `tests/web/test_firewall_transition.py` includes a test that after sealing, every Party A screen GET (1-8) returns 303 to `/step/9` and the response body contains no Party A-private field values from `sealed_party_a`.

### 4.4 Autofill scope (authoritative)

The autofill button on screens 3 and 10 populates `party_a_draft` (or `party_b_draft`) fully from `web/demo_data.py`'s canonical persona values, **including all fields that screens 4-6 would collect.** It does NOT skip screen 7 (sanity) or 8 (confirm).

- **Screen 7 under autofill:** the pairwise scenarios are replaced with a single pre-checked summary card titled "Autofilled answers — review and continue" showing all the autofilled values at once. Single CTA "Looks fine, continue." This is the simplification from §4.6 below.
- **Screen 8 under autofill:** identical to non-autofill flow (summary + seal CTA).

This keeps the autofill ~2-minute target without skipping the role-switch or the seal moment, which are the architecturally interesting parts of the demo.

### 4.5 Mediation invocation

The POST handler for screen 13 → 14 calls `runner.run_web_session(...)` **synchronously** on the request thread. The call takes 30-60 seconds (one LLM roundtrip for rationale). This is acceptable for a local pilot demo.

**UX during the wait:** screen 13's POST immediately returns an interstitial "Mediating — this takes 30-60 seconds" page with an htmx poll (every 2s) to `/mediate/status/{session_id}`. When the server-side handler finishes, the status route returns a redirect to `/step/14`. No SSE, no WebSocket — htmx polling is enough.

**Blocking note:** because the server is single-process and the mediation is blocking, only one mediation request runs at a time per server. Fine for pilot (one user); not fine for hosted deployment.

### 4.6 Screen 7 (sanity check) — simplified for level-up

The original spec wording called for "2-3 pairwise scenario comparisons auto-generated from the submitted utility." Generating coherent pairwise comparisons is non-trivial. For this level-up, screen 7 is simplified to a **"Review your answers"** screen: a summary card of every Party A input, with inline Edit buttons that jump back to the relevant step. The full pairwise-comparator feature is a post-pilot ticket.

Screen 13 mirrors this simplified shape for Party B.

---

## 5. Architecture and file structure

### New subtree: `web/`

```
web/
  __init__.py
  app.py                    # FastAPI app; Jinja template setup; includes routers
  state.py                  # WizardSession (cookie-keyed in-memory store)
  demo_data.py              # autofill payloads built from scenarios/sme_payment.py
  routes/
    __init__.py
    wizard.py               # per-screen step handlers (GET + POST per screen)
    mediate.py              # terminal handler: runs mediator, renders settlement
  templates/
    layout.html             # shared layout; Tailwind CDN link; htmx CDN link
    partials/
      progress_bar.html
      role_badge.html
      form_field.html
      firewall_card.html
    step_01_welcome.html
    step_02_dispute_context.html
    step_03_party_a_intro.html
    step_04_party_a_payment.html
    step_05_party_a_other_issues.html
    step_06_party_a_batna.html
    step_07_party_a_sanity.html
    step_08_party_a_confirm.html
    step_09_firewall_transition.html
    step_10_party_b_intro.html
    step_11_party_b_payment_and_other.html
    step_12_party_b_batna.html
    step_13_party_b_sanity_and_seal.html
    step_14_settlement.html
    settlement_impasse.html
    settlement_stall.html
  static/
    custom.css              # a handful of local tweaks on top of Tailwind
```

### New test subtree: `tests/web/`

```
tests/web/
  __init__.py
  conftest.py               # TestClient fixture; WizardSession cleanup
  test_welcome.py
  test_dispute_context.py
  test_autofill.py
  test_party_a_elicitation.py
  test_firewall_transition.py
  test_party_b_elicitation.py
  test_settlement.py
  test_session_state.py     # cookie continuity, browser refresh, back navigation
```

### Change to `src/runner.py` (minimal)

Add `run_web_session(submission: WizardSubmission, mediator_anthropic_factory: Callable) -> SettlementResult` alongside existing `run_scripted_session`.

```python
# Additions to src/runner.py

from pydantic import BaseModel
from typing import Callable

class WizardSubmission(BaseModel):
    """Everything the web layer collects, rendered for the runner."""
    dispute_context: dict            # {party_a_name, party_b_name, summary, disputed_amount_pence}
    party_a: dict                    # PartyInputs.model_dump() from web.state
    party_b: dict

class SettlementResult(BaseModel):
    status: str                      # "success" | "impasse" | "stall"
    settlement_markdown: str | None
    impasse_artefact: str | None
    decision_record_dump: dict | None

def run_web_session(
    submission: WizardSubmission,
    mediator_anthropic_factory: Callable,
    base_dir: Path | None = None,
) -> SettlementResult:
    """Translate wizard inputs into a scenario, run Phase 1, return result."""
```

`mediator_anthropic_factory` is the same dependency-injection hook used by `run_scripted_session` and `main.py --offline` (it returns a real `Anthropic()` instance or a MagicMock in tests). Mirrors the existing pattern; no new concept.

**Translation layer:** `run_web_session` constructs a transient `UtilityFunction` per party from `PartyInputs` (scaled to `disputed_amount_pence`), computes BATNA from `batna_*` fields using `compute_batna`, then feeds the mediator pipeline identically to `run_scripted_session`. The existing scenario module `scenarios/sme_payment.py` is only imported for the autofill payload; a user-entered dispute builds its `UtilityFunction` inline.

**Issue-space scaling:** `payment_amount` domain is rebuilt as `range(0, disputed_amount_pence, step)` where `step = max(50_000, disputed_amount_pence // 24)` (so ~24 increments regardless of disputed amount; minimum £500 step). The fixed 4-issue structure from `scenarios/sme_payment.py` otherwise applies unchanged.

**`.env` auto-load:** currently lives inline in `main.py`. Extract into `src/config.py::load_env()` (small additive module) and import from both `main.py` and `web/app.py`. This is the only strictly-new public symbol in `src/` beyond `run_web_session` / `WizardSubmission` / `SettlementResult`.

Existing `run_scripted_session` and `main.py` are not modified (beyond the one-line `from src.config import load_env` and the removal of their inline loader).

### Dependencies

Added to `pyproject.toml`:

```toml
dependencies = [
    # existing:
    "anthropic>=0.40.0",
    "pydantic>=2.8.0",
    "python-dotenv>=1.0.0",
    # new for web:
    "fastapi>=0.115.0",
    "uvicorn>=0.30.0",
    "jinja2>=3.1.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0.0",
    "pytest-mock>=3.12.0",
    "httpx>=0.27.0",        # required by FastAPI TestClient
]
```

Tailwind and htmx are CDN-loaded in `layout.html`; no Python dependency.

---

## 6. Data flow

1. Browser opens `http://localhost:8000/` (or `/step/1`). FastAPI sets a `wizard_session_id` cookie if absent.
2. `state.WizardSession.get_or_create(cookie)` returns the session dict from the in-memory store.
3. Each screen's handler (GET) renders its template with the session's current data. Each POST validates input, updates the session, and redirects or returns the next step's template.
4. Autofill button POSTs to `/autofill/party_a` (or `_b`), which loads the canonical persona from `demo_data.py` and writes it into the session, then redirects to step 4 (or step 11).
5. Screen 9 (firewall transition) is one-way: per §4.3 the POST handler copies `party_a_draft` into `sealed_party_a`, clears `party_a_draft`, sets `active_role = "party_b"`, and advances `current_step` to 10. Party B templates only read `party_b_draft`; `sealed_party_a` is accessed only by the mediate handler in step 13→14.
6. Screen 13's "Run mediation" POST calls `mediate.run_web_session(session_data)` → builds a transient scenario → delegates → mediator → `run_phase_1`. If no Nash settlement, falls back to impasse artefact. Renders `step_14_settlement.html` with the rendered markdown inline.
7. Download-as-markdown button serves the same markdown as `Content-Type: text/markdown` with `Content-Disposition: attachment`.

---

## 7. In scope / out of scope

### In scope for this level-up

- The 14-screen wizard.
- Parameterised commercial-payment scenario.
- Autofill on screens 3 and 10.
- Firewall transition screen.
- Settlement / impasse / stall rendering in browser.
- Download-as-markdown.
- Cookie-based session persistence across tab refresh within the same server run.
- `TestClient`-based route tests in `tests/web/`.

### Explicitly out of scope (deferred)

- Two-device (two-user) flow with session codes and invite links.
- Real conversational elicitation (chat-style delegate).
- User authentication, user accounts, persistent data store.
- Hosted deployment (Vercel / Render / Fly).
- Mobile / fully-responsive polish beyond Tailwind defaults.
- Multiple scenario templates beyond commercial payment.
- Rejection loop in the web UI (mediator supports it in Python; UI does not).
- Session state surviving server restart.

---

## 8. Testing strategy

### Invariants

- **Existing 112 tests pass unmodified.** The `src/` modules are not changed except for the additive `run_web_session`.
- **Wizard tests run under the same `pytest` invocation.** No separate test runner.

### New tests (concrete list)

Exactly these tests exist at the end of the level-up. Test count target: **131** (112 existing + 19 new).

`tests/web/test_welcome.py`
  1. GET `/` sets a cookie and returns 200 with "Start" button.
  2. GET `/step/1` is idempotent with same cookie.

`tests/web/test_dispute_context.py`
  3. POST `/step/2` with valid inputs redirects to `/step/3`.
  4. POST `/step/2` with `disputed_amount_pence=0` returns 400 with validation error.
  5. POST `/step/2` preserves previously entered values if user navigates back.

`tests/web/test_autofill.py`
  6. POST `/autofill/party_a` populates `party_a_draft` with canonical persona values; redirects to `/step/4`.
  7. POST `/autofill/party_b` populates `party_b_draft`; only allowed when `active_role == "party_b"`.

`tests/web/test_party_a_elicitation.py`
  8. Step 4 POST persists payment preferences; screen 5 GET shows them pre-filled on refresh.
  9. Step 6 POST persists BATNA; invalid probability out of [0,1] returns 400.

`tests/web/test_firewall_transition.py`
  10. POST `/step/9/seal` moves `party_a_draft` to `sealed_party_a` and clears `party_a_draft`.
  11. After seal, GET `/step/4` returns 303 to `/step/9`.
  12. After seal, GET `/step/10` returns 200 and body contains no `sealed_party_a` field values (specifically asserts party_a_draft's preferred_payment and walkaway values do not appear in the rendered HTML).
  13. GET `/step/9` post-seal is idempotent (re-renders the transition card).

`tests/web/test_party_b_elicitation.py`
  14. Party B elicitation screens mirror Party A behaviour.
  15. Step 13 POST with incomplete inputs returns 400.

`tests/web/test_mediate.py`
  16. Step 13 "seal" POST with mocked `mediator_anthropic_factory` (offline canned rationale) returns 200 with an interstitial HTML page containing an htmx poll targeting `/mediate/status/{sid}`; subsequent GET of the status endpoint (once mediation completes) returns 303 to `/step/14`.
  17. `/step/14` HTML contains "SETTLEMENT AGREEMENT", the dispute summary, and the rationale block.

`tests/web/test_session_state.py`
  18. New cookie on first GET; same cookie on second GET; two separate cookies yield two independent sessions.
  19. Concurrent POSTs to the same session serialise under the per-session `asyncio.Lock`; final state reflects the last request to acquire the lock (asserted via an artificial delay in a mocked handler).

**Existing 112 tests pass unmodified.** The `src/` modules are not changed beyond the additive `run_web_session`, `WizardSubmission`, `SettlementResult`, and the extracted `src/config.load_env`.

### Manual QA checklist (non-implementer)

Before declaring the level-up done, the non-implementer walks through:

1. Fresh browser (clear cookies). Open the app. Complete both parties with made-up numbers for a fake dispute. Confirm a coherent settlement renders in under 20 minutes.
2. Fresh browser. Click **autofill** on both party intro screens. Confirm end-to-end takes under 2 minutes and produces a settlement.
3. **Back-button attack:** after the firewall transition, press browser-back. Confirm the browser lands on the firewall transition screen (not back on Party A). Verify no Party A data is visible.
4. **Refresh resilience:** mid-wizard, refresh the browser. Confirm state survives and the user lands on the same step.
5. **Offline mode:** set `OFFLINE_MODE=1` and repeat step 2. Confirm no real API calls occur and the canned rationale appears.

A checked box for each of these five is the gate for declaring success criterion #1 met.

---

## 9. Deployment & runtime

### Development

```
.\.venv\Scripts\python.exe -m uvicorn web.app:app --reload --port 8000
```

### Pilot demo

```
.\.venv\Scripts\python.exe -m uvicorn web.app:app --port 8000
```

Open browser, start wizard. One command, one URL, zero auth.

### Configuration

- `.env` (already auto-loaded by `main.py`; will be auto-loaded by `web/app.py` the same way) provides `ANTHROPIC_API_KEY`.
- An `OFFLINE_MODE=1` env var forces the canned-rationale factory (mirrors the CLI `--offline` flag). Useful for pilot demos with flaky venue wifi.

### README update

Add a "Run the pilot demo" section to `README.md` with the two commands above and a short "how to walk a pilot SME through the wizard" paragraph.

---

## 10. Success criteria

This level-up is complete when:

1. A non-tech-savvy SME can complete the wizard without narration, entering their own dispute numbers, and see a rendered settlement in under 20 minutes on a warm laptop.
2. The autofill path produces a settlement in under 2 minutes end-to-end.
3. The firewall transition screen exists, is visually clear, and the Party B screens do not expose Party A's data.
4. `pytest -v` shows all tests green (existing + new).
5. The demo runs on battery, offline (if `OFFLINE_MODE=1` is set), with no external dependencies other than the CDN-loaded Tailwind/htmx (which degrade gracefully if the CDN is reachable at meeting start).
6. `README.md` has updated pilot-run instructions.

---

## 11. Known limitations at end of level-up

Worth naming explicitly so they are understood at pilot meetings:

- **No rejection loop surfaced in UI.** If a pilot SME disagrees with the proposed settlement, the current flow has no way to "propose a counter." The mediator supports it; the wizard does not yet.
- **No convergence if both sides dig in.** Because the `utility_updater` for rejections is still a no-op stub (inherited from the CLI MVP), even if rejection were surfaced, the loop would immediately go to impasse after 3 rejections rather than finding a richer settlement.
- **No scenario beyond commercial payment.** Any dispute the pilot brings that is not structurally "one party owes the other money" will feel awkward to fit into the wizard.
- **Settlement terms render as raw outcome keys (inherited from mediator).** The "terms" list on screen 14 shows `payment_amount: 8500`, not "Beta Holdings shall pay Alpha Consulting £8,500 within 30 days of this agreement." This is a limitation of the underlying `settlement.render_settlement_markdown` in the mediator core, not of the web layer — the web layer renders whatever markdown the mediator produces. Natural-language clause generation is a post-pilot follow-up in the mediator.

Each of these has a post-MVP work ticket implied but not detailed here.

---

## 12. Document status

**Version:** 1.0 (web-pilot design)
**Date:** 23 April 2026
**Authoritative scope:** presentation layer only; no changes to architectural or correctness-critical core beyond a single additive function in `runner.py`.
**Next step after approval:** implementation plan via `superpowers:writing-plans`.
