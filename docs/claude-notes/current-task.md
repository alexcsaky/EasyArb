# Current state — EasyArb

**As of:** 2026-04-24 (web pilot merged into `main`).
**Branch:** `main` (feat/easyarb-mvp merged; branch still exists on origin).
**Tests:** 139 passing end-to-end in ~2s.

## What's shipped

### Architecture MVP (Chunks 1-5 of the MVP plan)
- Deterministic classical core: utility representation, Nash bargaining, Pareto sort-scan, auto-coarsening, sensitivity analysis.
- Five role-scoped Anthropic clients, code-level firewall with `PrivateState`, BATNA elicitation (schema + LLM), Pydantic-validated preference elicitation with user/assistant retry alternation.
- Mediator with Phase 1, Phase 2 (issue expansion, per-party utility folding), Phase 3 rejection loop (batched rejection, 3-cap impasse, asymmetric rejection).
- Session orchestration (per-role files, atomic writes, D5 auto-advance on resume, stall handling with reminder clock).
- Settlement markdown renderer with rationale block; hard redaction filter with numeric rounding + string substring matching; privacy-tagged logger with session-end redaction.

### Web pilot (22 tasks across 5 chunks)
- **Local FastAPI app at `http://localhost:8000`**, server-rendered Jinja templates, htmx for step transitions, Tailwind CDN for polish — no build step.
- 14-screen wizard: welcome → dispute context → Party A (intro/payment/other-issues/BATNA/review/confirm-seal) → **firewall transition** → Party B (intro/payment-and-other/BATNA/review) → mediate interstitial → settlement/impasse/stall.
- Autofill buttons on screens 3 and 10 for ~2-min demos; real-flow runs ~15-20 min.
- Settlement downloadable as markdown.
- Cookie-backed session store; per-session `asyncio.Lock` serialises concurrent POSTs.
- Firewall enforcement via server-side GET guards that redirect sealed Party-A screens (1-8) back to `/step/9` — defeats the browser-back attack.

## Run the pilot

```powershell
.venv\Scripts\python.exe -m uvicorn web.app:app --port 8000
# Open http://localhost:8000/
# Set OFFLINE_MODE=1 for canned rationale (no API key needed)
```

## What's next

See `docs/claude-notes/decisions.md` for why the current shape; see the web-pilot spec §7 for the explicit out-of-scope list. The highest-value next move is **recruit 2-3 pilot SMEs** and run them through the wizard with a real dispute — everything else downstream depends on that signal.

Subsequent engineering work, in rough priority:
1. Natural-language settlement clauses ("Beta Holdings shall pay £8,500…" instead of `payment_amount: 8500`).
2. Two-device flow with session codes + invite links.
3. Rejection loop surfaced in the web UI.
4. Conversational (chat-style) elicitation replacing the wizard.
5. Hosted deployment + auth.
6. Multi-scenario templates beyond commercial payment.
7. Session persistence across server restart (SQLite).

Legal review and adversarial hardening sit above all of these if you're going to let a real SME sign real paperwork.
