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
6. **BATNA.** What would you do if this doesn't settle? (small-claims / arbitration / walk away). Cost estimate, duration (months), probability of success, probability of collection. Each has an "I don't know" helper that offers typical ranges.
7. **Sanity check.** 2-3 pairwise scenario comparisons auto-generated from the submitted utility: "Given what you've said, you'd prefer A over B. Does that match your intuition?" Each scenario has Accept/Disagree + an optional revision path (return to the relevant screen).
8. **Confirm & seal Party A.** Summary card with all Party A's answers. Single CTA "Seal Party A and continue to Party B."

### Stage 3 — Firewall transition (screen 9)

9. **Party A sealed.** Full-card screen with a lock icon and the message: "Party A's answers are now private to their delegate. You will now play Party B. Their submission will be collected fresh — none of Party A's numbers will appear." Back button is disabled on this screen — the transition is one-way by design.

### Stage 4 — Party B elicitation (screens 10-13)

10. **Party B intro.** Role-switch screen for Party B, with the **[Autofill as Party B]** button.
11. **Payment & other issues.** Mirror of screens 4-5 combined.
12. **BATNA.** Mirror of screen 6.
13. **Sanity check & seal Party B.** Mirror of screens 7-8 combined. CTA: "Run mediation."

### Stage 5 — Mediate & reveal (screen 14)

14. **Settlement.** The settlement markdown rendered inline with a "Why this settlement" rationale block at the top. Download as markdown button. In impasse or stall cases, the SPEC §11 artefacts render in place instead. For the pilot, there is no rejection UI — the mediator's rejection-loop support exists at the Python layer but is not surfaced on the web.

### UI affordances across all screens

- Persistent top progress bar showing current stage.
- Back button on every screen except screen 9 (firewall transition).
- A small "role badge" (Party A / Party B / Shared) in the top-right indicating current perspective.
- Every numeric input has visible validation errors inline.

---

## 4. Architecture and file structure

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

Add `run_web_session(wizard_data: WizardSubmission, mediator_factory) -> SettlementResult` alongside existing `run_scripted_session`. `WizardSubmission` is a Pydantic model containing both parties' complete inputs (utility + BATNA + dispute context). The function builds a transient scenario object, calls the existing mediator pipeline, and returns a `SettlementResult` (status, rendered markdown, decision record for logging).

Existing `run_scripted_session` and `main.py` are not modified and continue to work for CLI use and CI smoke tests.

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

## 5. Data flow

1. Browser opens `http://localhost:8000/` (or `/step/1`). FastAPI sets a `wizard_session_id` cookie if absent.
2. `state.WizardSession.get_or_create(cookie)` returns the session dict from the in-memory store.
3. Each screen's handler (GET) renders its template with the session's current data. Each POST validates input, updates the session, and redirects or returns the next step's template.
4. Autofill button POSTs to `/autofill/party_a` (or `_b`), which loads the canonical persona from `demo_data.py` and writes it into the session, then redirects to step 4 (or step 11).
5. Screen 9 (firewall transition) is one-way: the POST handler clears any "active role = party_a" marker, and the session preserves Party A's data in a structurally isolated field the Party B screens cannot read.
6. Screen 13's "Run mediation" POST calls `mediate.run_web_session(session_data)` → builds a transient scenario → delegates → mediator → `run_phase_1`. If no Nash settlement, falls back to impasse artefact. Renders `step_14_settlement.html` with the rendered markdown inline.
7. Download-as-markdown button serves the same markdown as `Content-Type: text/markdown` with `Content-Disposition: attachment`.

---

## 6. In scope / out of scope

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

## 7. Testing strategy

### Invariants

- **Existing 112 tests pass unmodified.** The `src/` modules are not changed except for the additive `run_web_session`.
- **Wizard tests run under the same `pytest` invocation.** No separate test runner.

### New tests

- **Route-level tests per screen** (GET renders, POST validates and redirects).
- **Autofill test:** clicking autofill on screen 3 leaves session in expected shape; step 4 loads with preselected values.
- **Firewall transition test:** after screen 9, Party A's data is not accessible through any Party B screen's GET response body.
- **Session cookie continuity:** submit screen 4, refresh, confirm state survives.
- **Settlement rendering test:** with mocked mediator client (reusing the `_offline` pattern), `POST /step/13/seal` returns HTML containing "SETTLEMENT AGREEMENT" and the dispute summary.
- **Target test count at end of level-up: ~130-140.**

### Manual / QA

Before declaring the level-up done, someone other than the implementer should walk through the full wizard, enter realistic numbers for a made-up dispute, and confirm the settlement output is coherent. Pilot SME pre-meeting checklist should include this run.

---

## 8. Deployment & runtime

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

## 9. Success criteria

This level-up is complete when:

1. A non-tech-savvy SME can complete the wizard without narration, entering their own dispute numbers, and see a rendered settlement in under 20 minutes on a warm laptop.
2. The autofill path produces a settlement in under 2 minutes end-to-end.
3. The firewall transition screen exists, is visually clear, and the Party B screens do not expose Party A's data.
4. `pytest -v` shows all tests green (existing + new).
5. The demo runs on battery, offline (if `OFFLINE_MODE=1` is set), with no external dependencies other than the CDN-loaded Tailwind/htmx (which degrade gracefully if the CDN is reachable at meeting start).
6. `README.md` has updated pilot-run instructions.

---

## 10. Known limitations at end of level-up

Worth naming explicitly so they are understood at pilot meetings:

- **No rejection loop surfaced in UI.** If a pilot SME disagrees with the proposed settlement, the current flow has no way to "propose a counter." The mediator supports it; the wizard does not yet.
- **No convergence if both sides dig in.** Because the `utility_updater` for rejections is still a no-op stub (inherited from the CLI MVP), even if rejection were surfaced, the loop would immediately go to impasse after 3 rejections rather than finding a richer settlement.
- **No scenario beyond commercial payment.** Any dispute the pilot brings that is not structurally "one party owes the other money" will feel awkward to fit into the wizard.
- **Settlement terms render as raw outcome keys.** The "terms" list on screen 14 shows `payment_amount: 8500`, not "Beta Holdings shall pay Alpha Consulting £8,500 within 30 days of this agreement." Natural-language clause generation is a follow-up.

Each of these has a post-MVP work ticket implied but not detailed here.

---

## 11. Document status

**Version:** 1.0 (web-pilot design)
**Date:** 23 April 2026
**Authoritative scope:** presentation layer only; no changes to architectural or correctness-critical core beyond a single additive function in `runner.py`.
**Next step after approval:** implementation plan via `superpowers:writing-plans`.
