# Key decisions and rationale

One-line record of the load-bearing calls. Longer-form design docs live in `docs/superpowers/specs/`.

## Architecture (MVP spec + addendum, 23 April 2026)

- **Hybrid LLM + classical, classical on the correctness-critical path.** Nash bargaining, Pareto filtering, the firewall, log redaction, and session state are all deterministic Python. LLMs only touch preference elicitation, persona responses, issue-expansion candidate generation, and rationale generation. Rationale is: correctness-critical code must be auditable, and LLMs are not auditable the way `pareto_frontier()` is.
- **No agent framework (LangChain, LangGraph, AutoGen, CrewAI).** These assume LLM-as-primary-reasoner; this system is the inverse. Plain Python stack traces are easier to debug and demonstrate to non-technical audiences.
- **£-denominated utility, pence stored as `int`.** Never `float` for monetary math; rounding errors compound across Nash products and sensitivity perturbations.
- **Pydantic `mode="before"` for type-rejection validators.** Default `mode="after"` runs post-coercion, so `float(1.5)` silently becomes `int(1)` and the "reject floats" guard is inert. Applied everywhere across `src/`.
- **Firewall at four layers:** code-level `PrivateState` access control, role-scoped `Anthropic()` clients for audit clarity, hard redaction filter on mediator-to-delegate content, LLM-as-judge as a soft signal only. Settlement terms are exempt from the filter — they're the mediator's legitimate output.
- **Session persistence per-role:** `sessions/{id}/{session,delegate_a,delegate_b,mediator}.json` + `log.jsonl`. Write-order invariant: `session.json` is written **last**, so a crash mid-update leaves the session recoverable with D5 auto-advance. Per-role file separation gives a filesystem-level firewall artefact.

## Web pilot (design doc 23 April 2026)

- **Primary user: pilot SMEs (design partners).** Secondary: academic/investor viewers. Chose C (pilot SMEs) over A/B because product-market-fit signal requires real engagement with real numbers; autofill on the Party-A and Party-B intro screens (screens 3 and 10) covers the A/B walk-through case.
- **Single-laptop, sequential Party A → Party B for the pilot.** Two-device invite flow is deferred; pilot SMEs rarely bring their counterparty to first meetings. The architecture already supports two devices via the per-role file layout — it's a UI addition, not an architecture change.
- **Local FastAPI + Jinja + htmx + Tailwind CDN.** Chose server-rendered HTML over React because there's no build step — same `pip install`, same `pytest`, same repo. React would burn a week of tooling for no demo benefit.
- **Hybrid wizard, not pure chat elicitation.** Non-tech SMEs freeze at blank text boxes; forms with sliders and radio groups are low-friction. Two free-text moments: the one-line dispute summary and the "why this figure?" explanation. The spec originally envisioned pure conversational elicitation (§5) — that's a post-pilot upgrade.
- **Parameterised commercial-payment template only, not multi-scenario.** User enters party names, summary, and disputed amount; the 4-issue structure (payment, timeline, interest, release) is fixed with ranges scaled to the disputed amount. Covers the majority of inbound pilot cases; multi-scenario templates (employment, service quality) require per-template schema + persona + BATNA framing — weeks of work.
- **Visible firewall transition (screen 9).** A full-card moment that says "Party A's answers are now sealed." Alternatives (continuous sequential wizard, split dual-pane) were rejected because they destroy the firewall narrative that's the product's architectural differentiator.
- **Server-side GET guards for the firewall.** After seal, any GET to screens 1-8 returns 303 to `/step/9`. The UX alternative ("back button greyed out") is defeatable in one keypress; server-side guards aren't.
- **BATNA uses each party's `preferred_payment_pence` as the stake, not the global `disputed_amount_pence`.** Using the global amount for both parties over-inflates the defendant's expected-recovery and hides IR settlements — the canonical autofill pair impassed instead of settling. This matches the scripted scenarios' semantics in `_build_utility_from_scripted`.
- **Synchronous mediation (30-60s blocking call) + htmx interstitial polling.** No SSE, no WebSockets, no Celery. The pilot runs one session at a time on localhost; simplicity wins.
- **In-memory session store, cookies for session ID.** No SQLite, no user accounts, no auth. Server restart loses sessions — acceptable for pilot (sessions are ~20 min).
- **Review-your-answers screen at position 7, not the LLM-generated pairwise-comparator the original spec described.** The full §5.3 sanity-pair generator is real work (coherent scenario pair selection, comprehensible rendering); deferred post-pilot.

## Process

- **Spec → plan → chunked subagent-driven execution with two-stage review.** Surfaced Pydantic bool-coercion bug, Starlette 1.0 TemplateResponse signature change, duplicate function definition risk, BATNA-stake mismatch — all would have shipped silently in a pure TDD flow.
- **Chunk 1 gets the most rigorous review.** Once the bug patterns surface, Chunks 2-5 can run with chunk-boundary reviews rather than per-task reviews. Halved execution time for Chunks 2-5 with no bug leakage.
- **Commits include `Co-Authored-By: Claude Opus 4.7 (1M context)` trailer.** Consistent across the branch for auditability.
