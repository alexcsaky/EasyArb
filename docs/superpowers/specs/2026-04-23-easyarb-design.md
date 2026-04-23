# EasyArb Design Addendum

**Status:** Design addendum to `SPEC.md` v1.0 (23 April 2026).
**Relationship to SPEC.md:** `SPEC.md` remains the primary architecture document. This addendum resolves eight design questions that `SPEC.md` left open or under-specified, and notes the concrete deltas to `SPEC.md` that the resolutions imply.
**Scope:** MVP only. All decisions here inherit the MVP posture from `SPEC.md` §1 and §17.

---

## 0. Why this addendum exists

`SPEC.md` is unusually complete for a 1.0 document — it has explicit open questions (§18), out-of-scope (§1.3), known limitations (§17), and a build order (§14.5). However, a careful read surfaces eight design decisions that an implementer would have to invent silently before writing the first module. This addendum pins them down so the implementation plan is unambiguous.

Each section below is of the form:

- **Decision:** the resolution, stated as a rule.
- **Rationale:** why this option over the alternatives considered.
- **Implementation impact:** the specific files, schemas, and tests affected.

A concluding section (§9) lists the exact deltas to `SPEC.md` the decisions imply.

---

## 1. D1 — Principal model: LLM persona with scripted override

### Decision

Each principal is realised as an **LLM persona call**, given a private persona prompt (stated preferences, BATNA drivers, communication style, latent interests for Phase 2 discovery). The delegate must elicit the persona's position through natural dialogue — the delegate does not see the persona prompt directly.

A **scripted-override mode** replays canned persona responses from `scenarios/sme_payment.py`. Scripted mode is used by:

- `tests/test_scenario.py` (deterministic end-to-end regression).
- Screen-recorded demos where reproducibility matters more than naturalism.

Persona mode is the default for live demonstrations.

### Rationale

- `SPEC.md` §16.1 requires "runs end-to-end without human intervention after initial inputs." §17 says "uses simulated principals." §14 calls `principal.py` a "CLI stub." These three are only consistent under this decision: simulated, automated, but still engaged in real dialogue.
- Persona mode is what gives the demo its narrative force — the delegate genuinely has to extract information, and Phase 2 issue expansion genuinely has to discover latent interests. Under a scripted principal, Phase 2's candidate generation is trivially grounded because the scenario author wrote the ground truth; the system isn't demonstrating discovery, it's demonstrating retrieval.
- Scripted override protects test determinism. LLM output is variable; regression tests need fixed inputs.

### Implementation impact

- `src/principal.py` becomes a full persona runner, not a CLI stub. It exposes a single interface `Principal.respond(question: str, intent: QuestionIntent) -> str` with two backends: `PersonaBackend` (LLM-driven) and `ScriptedBackend` (canned replies).
- `scenarios/sme_payment.py` carries two artefacts per party: a `PersonaDefinition` (used by `PersonaBackend`) and a `ScriptedReplies` dict (used by `ScriptedBackend`).
- **`PersonaDefinition` Pydantic schema** (authoritative):

  ```python
  class PersonaDefinition(BaseModel):
      party_name: str
      company_name: str | None
      background: str                          # 2-5 sentences of dispute context
      stated_interests: list[StatedInterest]   # issues the persona will volunteer
      latent_interests: list[LatentInterest]   # only revealed if probed (Phase 2 discovery)
      batna_drivers: BATNADrivers              # cost/duration/probability estimates persona reports
      communication_style: str                 # e.g. "direct and numeric" / "indirect, values relationship"
  ```

  `StatedInterest` / `LatentInterest` contain `issue_name`, `preferred_outcome`, and a private `£-equivalent` used by the persona to answer WTP questions. Full schema lives in `src/personas.py`.
- **`ScriptedBackend` keying strategy**: replies are keyed by `QuestionIntent` — a closed enum (`ASK_DISPUTE_FACTS`, `ASK_PREFERRED_PAYMENT`, `ASK_WALKAWAY_PAYMENT`, `ASK_WTP_FOR_ISSUE(issue_name)`, `VALIDATE_SCENARIO`, `PHASE2_INTEREST_CHECK(candidate)`, `RATIFY_PROPOSAL`, `REJECT_REASON`). The delegate emits a tagged intent alongside each question; scripted mode reads the dict, persona mode ignores the tag and phrases the question freely. A `fallback` key covers unknown intents.
- `tests/test_scenario.py` exclusively uses `ScriptedBackend` to avoid LLM variance in CI.
- `tests/test_firewall.py` is extended to include principal-persona LLM calls as a verified-isolated class of LLM touch points (§4 below).
- LLM temperature for persona calls is set to 0.2 or lower, consistent with `SPEC.md` §14.3.

---

## 2. D2 — Utility unit: £ hybrid anchored on payment

### Decision

Every issue's value contribution is represented in **£**. The payment amount issue anchors the scale (its value is literally the settlement payment in £). Every non-payment issue is elicited as a £-equivalent contribution — "this outcome is worth £X to me relative to the settlement's payment."

- **Total utility for a settlement** `s`: `u(s) = sum over issues i of contribution_i(s[i])`, all in £.
- **BATNA** remains as per `SPEC.md` §4.3 (expected-net-recovery in £).
- **Individual rationality check** in `SPEC.md` §7.2 step 3: `u_A(s) >= BATNA_A` — now well-defined, both sides in £.
- **Nash product**: `(u_A(s) − BATNA_A) × (u_B(s) − BATNA_B)`, in £².
- **"20% of stated preference range"** threshold from `SPEC.md` §3.3: 20% of the £ gap between the worst and best conceivable settlement for that party, computed directly from their elicited contributions.

### Rationale

- `SPEC.md` §4.3 and §5.2 silently use different units; §7.2 step 3 compares them directly. This is a modelling gap, not a presentational one.
- Monetary utility matches how SME disputants actually reason about commercial disputes. The phrase "how much is this worth to you in £?" is a natural question; the phrase "what's your utility weight on this?" is not.
- Sensitivity analysis per `SPEC.md` §7.4 becomes straightforward: perturb each issue's £-contribution by ±10% directly.
- A pure-normalised alternative (utility on [0,1], BATNA re-expressed as a reservation utility) is lighter-touch relative to the §5.2 schema, but requires a calibration question ("where does your walk-away option sit on [0,1]?") that is both unnatural and duplicative of the BATNA elicitation already performed.

### Implementation impact

- `src/utility.py` `ValueMap`/`UtilityFunction` models represent issue contributions as £ amounts (typed as `Decimal` or `int` pence, not `float`, to avoid silent rounding — see §10).
- The JSON example in `SPEC.md` §5.2 is revised (see §9.1 below). **The `weight` field is removed from the canonical schema**; it becomes a derived display quantity computed at presentation time from the range of `value_map` entries. Implementers must not treat §5.2's `weight` as an input.
- `src/nash.py` operates on £-typed utility and returns Nash products in £².
- `tests/test_nash.py` gains regression cases with hand-computed £ outcomes for the SME scenario.

---

## 3. D3 — Preference elicitation: anchored WTP/WTA with scenario validation

### Decision

Per issue, the delegate extracts:

- **Payment amount (anchor):** preferred amount and walk-away amount. The value_map between them is linear by default; non-linear shapes are deferred to post-MVP.
- **Non-payment issues:** (i) best outcome, (ii) worst outcome, (iii) **best-outcome £-contribution** relative to neutral — "how much £ would you pay to have this outcome?", (iv) **worst-outcome £-contribution** relative to neutral — this is `0` if the worst outcome is "absence of a positive" (e.g. no reference letter), and **may be negative** if the worst outcome is actively harmful compared to not dealing with the issue at all (e.g. `-£500` for a 90-day payment timeline reflecting cash-flow cost). Intermediate outcomes on discrete domains interpolate linearly between worst and best, unless the principal specifies otherwise during validation.

**Neutrality convention (authoritative):** contribution `0` represents the principal's baseline — the outcome that neither helps nor harms them. Best outcomes have positive £-contribution; worst outcomes have non-positive £-contribution. This resolves the ambiguity implicit in §9.1's `"90d": -500` example.

Each elicitation produces a structured Pydantic object validated on receipt from the LLM. The delegate is the only party that invokes the elicitation LLM call for its principal.

Validation per `SPEC.md` §5.3 (3-5 pairwise scenario comparisons) is unchanged. The validation prompt presents settlements constructed from the elicited utility function and asks the principal whether the implied preference matches their intuition.

### Rationale

- The delegate has a concrete numeric task to extract; this is easier to validate via Pydantic and to log than a rating task.
- The output shape maps 1-to-1 to the D2 value_map convention.
- Anchored WTP is noisy but the §5.3 validation protocol exists precisely to catch and correct that noise.
- Swing weighting (pair-comparisons to back out £-equivalents) would be more rigorous but costs extra LLM rounds per issue; revisit post-MVP if validation failure rates exceed ~30%.

### Implementation impact

- `prompts/delegate_elicit.md` asks the structured WTP/WTA questions per issue type.
- `prompts/delegate_validate.md` is unchanged in intent but must render settlement descriptions in £-denominated terms.
- Pydantic schemas in `src/utility.py`:
  - `IssueDefinition`: name, domain (list of discrete outcomes), type (monetary anchor vs derived).
  - `ValueMap`: outcome → £-contribution.
  - `UtilityFunction`: map of issue_name → ValueMap, plus reservation_value per issue.
- `tests/test_scenario.py` asserts that after elicitation, utility and BATNA are both in £, and that the scenario's known ground-truth positions are recoverable within a tolerance.

---

## 4. D4 — Firewall: defense in depth

### Decision

The firewall is enforced at four independent layers.

**Layer 1 — Code-level access control** (per `SPEC.md` §6, unchanged).

- A delegate object has no attribute, method, or reference that can reach the other delegate's private state or the mediator's private-to-other-party data.
- Verified by `tests/test_firewall.py` assertions.

**Layer 2 — Role-scoped Anthropic clients.**

- `src/clients.py` exposes exactly five `Anthropic()` client instances by role: `delegate_a_client`, `delegate_b_client`, `mediator_client`, `persona_a_client`, `persona_b_client`.
- Each has its own system prompt template and its own log destination.
- The Anthropic API is stateless per-call, so isolation is really about auditability: you can read `src/clients.py` and `src/delegate.py` together and confirm by inspection that `delegate_a` never uses `mediator_client`.
- A single Anthropic API key backs all clients. Per-role keys are not required.

**Layer 3 — Hard redaction filter on mediator-to-delegate content.**

- Every piece of content the mediator transmits to a delegate (issue expansion candidates, proposed settlements, rationale text) passes through `src/redaction.py::filter_for_delegate(content, target_delegate, session_state) -> content_or_raise`.
- The filter scans for matches of the *other* party's private values (weights, reservation values, BATNA inputs, specific numeric preferences). **Match semantics (authoritative):**
  - **Numeric match:** the private value is considered leaked if any of the following appears in the output: the exact value, the value rounded to the nearest £1, £100, or £1,000, or any representation within ±0.5% of the value.
  - **String match:** case-insensitive, whitespace-normalised substring match of length ≥ 4 characters.
  - The filter scans both the structured output field values (per Layer 4) and the final free-text rendering of the rationale. Structured output is scanned field-by-field; free text is scanned as a single normalised string.
- **Exemption:** the *proposed settlement terms themselves* are exempt from the filter. A settlement value landing within ±0.5% of a private reservation value is the expected behaviour of an IR-binding settlement, not a leak. Concretely, the filter is applied to `rationale_text` and `phase2_candidate_description` outputs, not to `settlement_terms` outputs. This is enforced structurally by the Pydantic schemas — settlement fields live on a separate model that the filter never receives.
- The mediator's **rationale generation prompt** includes an explicit negation list: "The following values must not appear in the output: [list]." This prevents omit-leaks where an LLM hallucinates a number that happens to be correct.
- On filter hit, the mediator regenerates (up to 3 attempts). **Each retry augments the negation list with the specific offending substring(s) from the prior attempt**, so temperature variance cannot silently reproduce the same leak. If three attempts all fail, the session fails with a logged `FirewallViolation` record — no silent fallthrough.

**Layer 4 — Pydantic-validated structured output + LLM-as-judge (soft).**

- Every mediator LLM call uses a typed output schema. The redaction filter operates on the structured output, not free text.
- An LLM-as-judge verifier reads rationale output and flags potential leakage. **Advisory only** — its output is logged, never a gate. The hard filter (Layer 3) is the gate.

### Rationale

- `SPEC.md` §6.4 treats the firewall as a correctness property. Defense in depth makes that property auditable at multiple levels rather than depending on a single filter's correctness.
- Separate `Anthropic` clients have no functional benefit (the API is stateless per call) but make the audit story concrete. An academic/investor reviewer can trace exactly which prompt each call carries.
- Pydantic-validated output means the filter is schema-aware, not regex-fishing through free text.
- LLM-as-judge is a known-imperfect check; placing it as a soft signal lets it help without making the system brittle to LLM variance.

### Implementation impact

- New module `src/clients.py` with the five clients and a guard function `get_client_for_role(role) -> Anthropic`.
- New module `src/redaction.py`:
  - `filter_for_delegate(content, target_delegate, session_state)` — hard filter.
  - `redact_log_entry(entry, privacy_map)` — used at session-end (see §8).
  - Own test suite `tests/test_redaction.py`.
- `prompts/mediator_rationale.md` includes a `{{negation_list}}` template slot populated by the mediator at runtime.
- `tests/test_firewall.py` gains:
  - Test that rationale output containing party B's reservation value is rejected by `filter_for_delegate`.
  - Test that the mediator retries up to 3 times, then raises.
  - Test that principal-persona LLM calls (D1) never see the other persona's prompt.
  - Test that delegate LLM calls never see any mediator-internal state outside approved channels.

---

## 5. D5 — Session orchestration: single process, sequential, per-role files

### Decision

A session runs in a **single Python process**. Delegates elicit **sequentially**, not concurrently. Session persistence splits by role:

```
sessions/{session_id}/
  session.json          # shared metadata: id, phase, timestamps, final settlement, outcome
  delegate_a.json       # private to A: persona output, elicited utility, validated scenarios
  delegate_b.json       # private to B: same
  mediator.json         # both parties' submissions, decision records, Pareto frontier, Nash computations
  log.jsonl             # structured privacy-tagged events (live; deleted at session-end)
  audit.log.jsonl       # redacted audit trail (post-session, 90-day retention)
```

**Submission semantics**: each role file has a top-level key `submission` with shape `{ "status": "submitted" | "in_progress" | "not_started", "utility": <UtilityFunction>, "batna": <BatnaValue>, "validated_at": <timestamp> }`. Phase 1 triggers when both `delegate_{a,b}.json` show `submission.status == "submitted"`.

**Write-order invariant (authoritative):** `session.json` is written **last** on any state transition and is the single source of truth for phase state. Role files and `mediator.json` are written first (atomically via write-temp + rename). On startup, the session reads `session.json`'s phase field; role files are consulted only for their *data*, not to infer phase. This prevents an interrupted session from mis-inferring state when a role-file update has landed but the phase commit has not.

**Resume-on-interrupt**: on startup with a given `session_id`, the session reads `session.json`'s phase, verifies that the data in role files matches the phase's expected state, and resumes from the next action.

- If a role file is **missing data** that `session.json`'s phase says should exist, the session raises `CorruptSessionState` — this indicates a disk-level failure or hand-editing, not a normal crash.
- If a role file contains **more data** than `session.json`'s phase expects (e.g., `delegate_a.json` has a completed submission but `session.json` says we are still mid-elicitation), this is the **expected crash-recovery case**: the session advances `session.json`'s phase forward to match the role files, logs a `phase_advanced_on_resume` event, and continues. This is strictly safe under the write-order invariant — role files commit first, `session.json` commits last.

### Rationale

- Sequential elicitation matches `SPEC.md` §3.2's "temporally isolated" wording and produces a linear, readable event log — valuable for the investor/academic demo narrative.
- Per-role JSON files give a **filesystem-level** firewall artefact: `cat sessions/{id}/delegate_a.json | grep <B's private values>` visibly confirms the absence of cross-party data during code review.
- A single process keeps stack traces linear and debugging tractable. Concurrency via asyncio adds failure modes (race conditions on logs, partial writes) without buying anything the spec requires.
- Per-role file separation is also forward-compatible with a future multi-process deployment; the file boundary is already the firewall boundary.

### Implementation impact

- `src/session.py`:
  - `Session.create(session_id, scenario) -> Session`.
  - `Session.load(session_id) -> Session`.
  - `Session.advance()` — drives phase transitions based on file state.
  - Atomic write helpers (write to temp, rename) to avoid partial-write on interrupt.
- `src/delegate.py` reads/writes only its own role file plus the session metadata file.
- `src/mediator.py` reads role files only through defined accessors that tag returned data with privacy context; writes only to `mediator.json` and `session.json`.
- `tests/test_session.py` — new. Tests: create → elicit A → interrupt → resume → elicit B → Phase 1 → persist → resume → Phase 2 (etc.).

---

## 6. D6 — Phase 2 grid budget

### Decision

- **Settlement grid budget:** ≤ 500,000 settlements. The mediator computes the grid size before enumeration and triggers fallbacks if the budget would be exceeded.
- **Per-candidate domain cap:** Phase 2 candidate issues are limited to ≤ 4 discrete values. The mediator's issue-expansion prompt explicitly requests ≤ 4 options per candidate.
- **Candidates per Phase 2 round:** up to 5 (per `SPEC.md` §3.4). Candidates whose addition would bust the grid budget after all other Phase 2 accepted candidates are rejected with a logged reason.
- **Auto-coarsening fallback:** if the starting grid alone approaches the budget, the `payment_amount` step size is **doubled iteratively** until the grid fits (e.g. for the SME scenario in `SPEC.md` §15.2: £500 → £1,000 → £2,000). The general rule — "double step size until fit" — applies regardless of scenario payment range. Coarsening events are logged with old and new step sizes.
- **Pareto filtering** uses two-dimensional sort + single scan (O(N log N)) — sort settlements by `u_A` descending, scan tracking the running max `u_B` seen; any settlement with `u_B ≤ running_max` is dominated.

### Rationale

- At the budget cap, Pareto filtering completes in well under a second and memory footprint is acceptable for a Python dict-per-settlement representation.
- Coarsening preserves the MVP's tractability without requiring a lazy-enumeration algorithm (branch-and-bound on Nash product), which would be more code and less auditable.
- The 4-value cap per candidate is a soft guardrail against LLM candidates with exploding domains (e.g., "payment schedule" with 10 options). It is not a model-theoretic limit; post-MVP can lift it with a smarter enumeration strategy.

### Implementation impact

- `src/nash.py::enumerate_grid(issues) -> list[Settlement]` with upfront size computation and a `GridTooLarge` error if the budget is still exceeded after coarsening.
- `src/nash.py::pareto_filter(settlements, utility_fn_a, utility_fn_b) -> list[Settlement]` implements the sort-scan variant.
- `src/mediator.py::coarsen_payment_grid_if_needed(scenario) -> scenario_or_coarsened` with logging.
- `tests/test_nash.py`:
  - Grid enumeration correctness and size-computation at cap.
  - Pareto filter correctness on hand-computed cases.
  - Coarsening triggers at the expected threshold.

---

## 7. D7 — Rejection-loop semantics

### Decision

- **Impasse trigger:** the session terminates as impasse when either (a) one party reaches 3 rejections with no mutual acceptance, or (b) the IR set becomes empty after a rejection-driven utility update *and* the Phase 2 budget (max 2 rounds per `SPEC.md` §3.4) is exhausted.
- **Batched same-proposal rejection:** Phase 3 is **synchronous** per `SPEC.md` §3.5 — both principals receive the proposal at the same time and the mediator waits for both responses before advancing. If both respond `reject`, the mediator gathers both rejection reasons, folds both into their respective utilities, and re-optimises **once**. "Batching" here is a deterministic synchronous barrier, not an async collect-with-timeout; there is no wall-clock timeout between the two rejections. The asymmetric case (one accepts, one rejects) follows `SPEC.md` §9.4 instead — no batching applies.
- **IR-empty mid-session with Phase 2 budget remaining:** auto-triggers Phase 2 rather than terminating. The system is trying to create value; Phase 2 is the tool designed for exactly this.
- **No scenario re-validation after rejection-driven utility updates.** Rejection is itself evidence of miscalibration; imposing another 3-5 scenario validation round would feel interrogative. The update is logged with before/after values.
- **Asymmetric rejection** (`SPEC.md` §9.4): spec-defined behaviour unchanged. The previously-accepting party re-reviews the revised proposal. Their rejection count only increments if they reject it.

### Rationale

- Batching prevents incoherent rejection semantics: if you process sequentially, Party A's utility update changes the optimisation state, so Party B is effectively rejecting a different settlement than the one both parties saw — making "why did you reject?" meaningless.
- IR-empty + Phase 2 remaining is the canonical case Phase 2 is designed for; auto-triggering is strictly better than terminating and makes the rejection loop value-creating rather than just value-finding.
- Re-validation after rejection would add cost without clear benefit in the MVP; the rejection itself carries the corrective signal.

### Implementation impact

- `src/session.py::RejectionHandler` tracks per-party rejection counts and drives the state machine.
- `src/mediator.py::optimise_from_current_state(session)` is the single entry point after any rejection, batched-or-not.
- `tests/test_scenario.py`:
  - Case where A rejects, B accepts → re-optimise, both accept.
  - Case where both reject same proposal → batched re-optimise.
  - Case where rejection collapses IR set but Phase 2 budget exists → Phase 2 triggers.
  - Case where 3 rejections from one party → impasse with correct artefact.

---

## 8. D8 — Privacy-tagged logs and redaction pass

### Decision

- **Every log entry** is a structured JSON object. Every field carries a `privacy` tag drawn from the fixed enum:
  - `public` — phase transitions, timestamps, session IDs, scenario identifiers.
  - `shareable_via_mediator` — proposed settlement terms, joint-principle rationale, Phase 2 neutral descriptions.
  - `private_a` / `private_b` — one party's private data (weights, value-maps, reservation values, BATNA inputs, raw principal conversation, delegate-internal utility representations).
  - `private_both` — mediator-only state that touches both parties (full decision record inputs, Nash computations with both utilities visible).
  - `firewall_violation` — the violating content from a Layer 3 filter hit (§4 D4). **Violation records are preserved verbatim in `audit.log.jsonl`**, not redacted, because the point of the audit trail is to make firewall failures investigable. Violations are stored as a structured record `{ "type": "firewall_violation", "attempted_at": <ts>, "violating_content": <string>, "matched_private_field": <field_ref> }`; the `matched_private_field` is a *reference* (e.g. `"delegate_b.submission.utility.payment_amount.reservation_value"`), not the value itself. Any system that produces a firewall_violation record has already failed; preserving the record lets the cause be diagnosed.
- **Tag co-location:** the privacy tag is structural data adjacent to the field, not a comment. Concretely: each log entry is modelled as a Pydantic object whose fields carry privacy metadata; the JSON writer emits the tag alongside the value (e.g., `{"event": "elicitation_complete", "_privacy": {"utility_a": "private_a", "batna_a": "private_a"}, "utility_a": {...}, "batna_a": 12345}`).
- **Live log:** `sessions/{id}/log.jsonl` with values intact during the session.
- **Redaction pass at session-end:** a pure function `redact_log_entry(entry, privacy_map) -> redacted_entry` walks each entry, replacing fields tagged `private_*` with structural placeholders preserving type and shape:
  - Numbers: `{"value": "<redacted:private_a>", "type": "number"}`
  - Strings: `{"value": "<redacted:private_a>", "type": "string", "length": 47}`
  - Structured objects: recursively redacted.
- The redacted stream is written as `audit.log.jsonl`. The original `log.jsonl` is then deleted.
- **Retention:** 90 days. A cleanup pass at session startup deletes any `audit.log.jsonl` older than 90 days.
- **Mediator decision records** (`mediator.json`) are subject to the same redaction at session-end.
- **Settlement documents** (generated per §10 of `SPEC.md`) follow the spec's 30-day retention independently of the audit log.

### Rationale

- Co-locating the tag with the field makes the redaction pass a pure mechanical transformation — no context-dependent inference, no silent leaks where a tag is missing.
- Preserving type + shape in placeholders means audit tools can verify event sequencing, frequency, and structural correctness without exposing values. This is the auditability property `SPEC.md` §6.4 and §12.1 both point to.
- A single redaction module with its own tests is simpler and safer than splitting the log into two live streams (structural vs detailed), which would duplicate the event schema.

### Implementation impact

- `src/logger.py` — new module exposing structured logging primitives with privacy-tagged Pydantic event models.
- `src/redaction.py` also hosts `redact_log_entry` and `redact_decision_record`.
- `tests/test_redaction.py`:
  - Synthetic log entry → redacted form preserves non-private fields, redacts private ones, preserves structure.
  - **Scoped property test:** for any log entry, after redaction, no private-field value whose absolute magnitude ≥ £100 *and* no private string field of length ≥ 6 characters appears in any non-`private_*` field of the output. The magnitude/length thresholds exist to avoid false positives on trivial values like `0`, `1`, counts, or `"yes"`/`"no"` that legitimately appear in public fields; firewall-relevant private values always exceed these thresholds. **Maintenance rule:** any new private field whose legitimate values can fall below these thresholds must be listed in an explicit per-field override in the test, or tagged out of the property test entirely — silent threshold drift is a regression risk.
  - Mediator decision record redaction round-trip.
  - Firewall-violation records are preserved verbatim (not redacted) by a dedicated assertion.

---

## 9. Deltas to SPEC.md

The following sections of `SPEC.md` are modified or clarified by this addendum. When implementing, treat this addendum as authoritative where it conflicts.

### 9.1 §5.2 — utility function shape

The JSON example becomes:

```json
{
  "issues": {
    "payment_amount": {
      "type": "monetary_anchor",
      "domain": [0, 500, 1000, "...", 12000],
      "value_map": {"0": 0, "500": 500, "...": "...", "12000": 12000},
      "reservation_value": 8500
    },
    "payment_timeline": {
      "type": "derived",
      "domain": ["immediate", "30d", "60d", "90d"],
      "value_map": {"immediate": 1500, "30d": 1000, "60d": 0, "90d": -500},
      "reservation_value": 0
    },
    "reference_letter": {
      "type": "derived",
      "domain": ["yes", "no"],
      "value_map": {"yes": 1200, "no": 0},
      "reservation_value": 0
    }
  }
}
```

All values are in **£** (or signed £ where negative contributions reflect worse-than-neutral outcomes). `weight` is no longer a canonical field; any display rendering of weights is derived at presentation time from the range of value_map entries.

### 9.2 §6.4 — firewall verification

The firewall test suite is extended to cover:

- Principal-persona LLM calls (from D1) as a fifth and sixth class of LLM touch point verified against cross-party access.
- The hard redaction filter (`filter_for_delegate`) from D4 Layer 3, including retry-and-fail behaviour.
- Role-scoped Anthropic clients from D4 Layer 2 — a structural test that no non-mediator client is imported in code paths that touch both parties' data.

### 9.3 §7.2 step 3 — individual rationality check

Clarified: both sides of the comparison are in £ under D2. Specifically, the filter `{s : u_A(s) >= BATNA_A AND u_B(s) >= BATNA_B}` operates on £-valued utilities and £-valued BATNAs without a unit-conversion step.

### 9.4 §9 — rejection handling

Extended per D7 with batched same-proposal rejection, auto-trigger of Phase 2 on IR-empty, and the explicit impasse triggers listed in §7 above.

### 9.5 §12.1 and §12.2 — logging and retention

Extended per D8 with the concrete privacy tag enum, the redaction pass, and the 90-day cleanup mechanism.

### 9.6 §14.4 — session persistence layout

`SPEC.md` §14.4 prescribes a single `./sessions/{session_id}.json` file. D5 overrides this: session state is split across a per-session directory `sessions/{session_id}/` containing `session.json` (shared metadata, phase), `delegate_a.json`, `delegate_b.json`, `mediator.json`, `log.jsonl`, and (post-session) `audit.log.jsonl`. The write-order invariant and resume semantics in §5 above apply.

### 9.7 §13 — file structure

Three new modules added to `/src`:

```
/src
  clients.py             # role-scoped Anthropic client instances (D4)
  redaction.py           # hard filter for mediator output; log redaction pass (D4, D8)
  logger.py              # privacy-tagged structured logging (D8)
  principal.py           # UPGRADED: persona runner + scripted override (D1)
  session.py             # UPGRADED: per-role file layout (D5)
  ...
```

Existing modules keep their responsibilities; `principal.py` and `session.py` gain the upgrades described above. `issue_expansion.py` from `SPEC.md` §13 stays as specified; D6's grid-budget and coarsening logic lives there (or in `mediator.py` for the caller), not in a new module.

Two new test modules:

```
/tests
  test_redaction.py      # D4 hard filter + D8 redaction pass
  test_session.py        # D5 per-role file layout + resume-on-interrupt
```

`tests/test_firewall.py` is extended per §9.2.

### 9.8 §14.5 — build order

Preserved. Two small insertions:

- **After step 3** (firewall-enforced delegate and mediator skeletons): wire up `clients.py` and per-role Anthropic clients; add a no-op firewall test confirming clients don't cross-reference.
- **After step 5** (LLM-driven preference elicitation): implement `principal.py` persona runner, scripted mode, and a smoke test against `scenarios/sme_payment.py`.

The revised order (with original-step cross-reference in brackets):

1. Scenario and utility representation (`utility.py`, `scenarios/sme_payment.py`).  *[= SPEC step 1]*
2. Nash bargaining and Pareto filtering (`nash.py`) with unit tests on known cases.  *[= SPEC step 2]*
3. Firewall-enforced delegate and mediator skeletons (`delegate.py`, `mediator.py`, `firewall.py`) with firewall tests.  *[= SPEC step 3]*
4. **NEW:** `clients.py` + per-role Anthropic clients.
5. BATNA elicitation and computation (`batna.py`).  *[= SPEC step 4]*
6. LLM-driven preference elicitation and validation.  *[= SPEC step 5]*
7. **NEW:** `principal.py` persona runner + scripted override mode + scenario smoke test.
8. Mediator decision logic with sensitivity analysis.  *[= SPEC step 6]*
9. Issue expansion (Phase 2) with budget and coarsening (D6).  *[= SPEC step 7]*
10. Rationale generation with filtering (D4 Layer 3).  *[= SPEC step 8]*
11. Settlement document generation.  *[= SPEC step 9]*
12. Session persistence and termination handling (D5, D7).  *[= SPEC step 10, expanded]*
13. Privacy-tagged logging and session-end redaction (D8).  *[NEW; was implicit in SPEC §12]*

General rule for the cross-reference: original SPEC steps 4–10 shift to 5, 6, 8, 9, 10, 11, 12 respectively; the two inserted steps (new 4 and new 7) are the only additions.

---

## 10. Cross-cutting implementation notes

### 10.1 Numeric representation

Monetary values are represented as **integer pence (`int`) or `Decimal`**, never `float`. Float arithmetic on £ values introduces silent rounding errors that accumulate across Nash products and sensitivity perturbations, and they can cause near-identical settlements to diverge spuriously under the Pareto filter.

### 10.2 LLM temperature and determinism

Consistent with `SPEC.md` §14.3, all LLM calls set `temperature ≤ 0.2`. The system does **not** assume full determinism; Pydantic validation and downstream filtering (D4) handle LLM variance.

### 10.3 Error handling philosophy

- **Firewall violations** are critical errors: the session fails loudly with a logged violation record. No silent fallthrough.
- **LLM validation failures** retry up to 3 times with the same prompt before raising.
- **Enumeration budget exceeded** after coarsening raises `GridTooLarge`; the mediator logs the scenario and surfaces an actionable error to the caller.

### 10.4 Dependencies unchanged

Per `SPEC.md` §14.2: `anthropic`, `pydantic`, `pytest`, standard library. No additional dependencies required by this addendum.

---

## 11. Acceptance check for this addendum

This addendum is considered complete when, for each of D1–D8, an implementer can answer:

1. What is the decision?
2. Why this option over alternatives?
3. Which files/modules/tests does it touch?
4. Which section of `SPEC.md` does it modify?

If any answer is unclear after reading this document, that section is a defect to fix before the implementation plan is drafted.

---

## 12. Document status

Version: 1.0
Date: 23 April 2026
Author: brainstorming session with the project owner
Authoritative where it conflicts with `SPEC.md`.
Next step after approval: implementation plan via `superpowers:writing-plans`.
