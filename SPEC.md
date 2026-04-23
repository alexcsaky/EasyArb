# AI-Mediated Dispute Resolution: System Specification

## 1. Purpose and scope

This document specifies the architecture and behaviour of an AI-mediated dispute resolution system. The system is designed to help two parties in a commercial dispute reach a mutually acceptable settlement faster and more cheaply than traditional alternatives (solicitors, arbitration, court).

The MVP defined in this specification is a functional demonstration of the architecture on a single scenario type (SME-to-SME commercial payment dispute). It is not a production system. It is intended to produce evidence that the architecture works, and to serve as a demonstrable artefact for conversations with academics, researchers, developers, investors, and potential customers.

### 1.1 Product positioning

The system is positioned as a pre-escalation step. The target user is a party in a commercial dispute who is considering (or already beginning) a formal process such as solicitor engagement, arbitration, or small claims proceedings. The value proposition is: significantly faster and cheaper resolution, at some cost in settlement quality compared to full human mediation.

The product is not positioned as a replacement for arbitration or court. It is positioned as a first step that may resolve the dispute before those steps become necessary.

### 1.2 In scope for this specification

- Architecture of the mediation system
- Behaviour of delegate agents, mediator, and principal interfaces
- Elicitation, validation, and issue expansion protocols
- Solution concept and optimisation approach
- Session flow, termination, and failure modes
- Output format and trust commitments

### 1.3 Out of scope for this specification

- User interface design beyond what is required for the MVP to be demonstrable
- Commercial model, pricing, go-to-market
- Legal enforceability analysis
- Integration with external services (payments, e-signature, document storage)
- Multi-party (>2) negotiation
- Continuous issue spaces
- Jurisdictional variation
- Authentication, access control, account management
- Marketing copy

## 2. Core architectural commitments

These commitments are treated as fixed for the MVP. Changes require revisiting the specification explicitly.

### 2.1 Closed system

The system operates only when both parties to the dispute have opted in and are interacting with the system through their respective delegates. The system does not operate when one party is represented by a human negotiator, another AI system, or any agent outside this architecture.

Rationale: The cooperative mechanism depends on both sides operating under the same rules. Mixed-architecture deployment creates exploitation asymmetries that invalidate the design.

Known consequence: This creates a two-sided adoption problem. One party must persuade the other to join the system. Product messaging, onboarding, and the explanation of value are load-bearing. For the MVP, we assume both parties have agreed to participate. How to convert one-party interest into two-party participation is a product question not addressed in this specification and must be resolved separately.

### 2.2 Two delegates plus one neutral mediator

Each party has a dedicated delegate. The two delegates do not interact with each other directly. All cross-party communication is mediated through a single neutral mediator system that holds private information from both parties behind an enforced information firewall.

### 2.3 Hybrid LLM-plus-classical architecture

The system is a hybrid. LLM capability is used for:
- Natural-language elicitation and validation of preferences, BATNAs, and dispute facts
- Translation of unstructured principal input into structured utility representations
- Issue expansion: generation of latent issues that may unlock settlement
- Generation of user-facing rationale for proposed settlements

Classical computation is used for:
- Pareto frontier identification
- Nash bargaining solution selection
- Sensitivity analysis
- Firewall enforcement
- Session state management

Rationale: LLMs are genuinely better at open-ended creative generation and natural-language understanding. Classical optimisation is genuinely better at deterministic search over well-defined spaces. This split matches both tasks to their strongest tool and produces outputs that are auditable where auditability matters (the mediator's decision) and flexible where flexibility matters (elicitation).

### 2.4 Solution concept: Nash bargaining

The mediator selects settlements that maximise the product of each party's utility gain over their BATNA. This is Nash bargaining, chosen for the MVP because:
- It is scale-invariant (does not require interpersonally comparable utility)
- It is axiomatically justified
- It is computationally tractable on discrete issue spaces
- Parties can intuitively understand it as "proportional share of the mutual gain"

More sophisticated or context-dependent solution concepts (Kalai-Smorodinsky, weighted utilitarian, party-chosen) may be introduced in later versions.

### 2.5 Bounded-damage incentive properties

Myerson-Satterthwaite (1983) establishes that no mechanism can simultaneously achieve Pareto efficiency, incentive compatibility, individual rationality, and budget balance in bilateral bargaining with two-sided private information. The MVP gives up full incentive compatibility and instead targets bounded damage: misrepresentation should rarely be profitable, rarely identifiable as profitable, and small in expected value when profitable.

For the MVP, this is operationalised as a sensitivity test: small changes in reported preferences should produce small or zero changes in the proposed settlement. Settlements that are highly sensitive to reported values are flagged for additional verification.

### 2.6 Principal sovereignty

All decisions binding on a principal require explicit principal approval. Delegates propose, elicit, and translate; they do not commit. Principals retain the right to reject any proposed settlement, terminate the process at any time, or override their delegate's modelling of their preferences.

## 3. Session flow

A mediation session proceeds through the following phases.

### 3.1 Onboarding (out of scope but assumed)

Both parties have been informed about the system, have consented to participate, and have accepted the terms (including data handling and the non-legally-binding nature of proposed settlements until signed).

### 3.2 Asynchronous elicitation

Each principal is interviewed by their delegate independently and asynchronously. The two elicitations are temporally isolated (they can occur at different times) and informationally isolated (each delegate has no access to the other's elicitation).

Elicitation covers:
1. Dispute facts (what happened, what documents exist, what is claimed by each side)
2. Stated issues (what the principal believes is at stake)
3. Preferences over stated issues (what the principal wants, translated into a structured utility function)
4. BATNA (what the principal would do if no settlement is reached; see Section 4)
5. Reservation values (below which the principal would reject settlement on each issue)

Each delegate validates the principal's preferences via scenario testing (Section 5) before submitting to the mediator.

The mediator does not act until both delegates have completed elicitation.

### 3.3 Phase 1: Base optimisation

Once both delegates have submitted structured utility representations, the mediator:
1. Enumerates the settlement grid over the stated issue space
2. Computes each party's utility for each settlement, and each party's utility for their BATNA
3. Filters to settlements that are individually rational for both parties (each party's utility at the settlement exceeds their BATNA utility)
4. Filters to Pareto-efficient settlements within the individually rational set
5. Selects the Nash bargaining optimum (the settlement maximising the product of utility gains over BATNA)

If a Nash bargaining settlement exists and provides each party with a utility gain over BATNA exceeding 20% of their stated preference range, it is proposed (see Section 7). The threshold of 20% is an initial heuristic chosen to distinguish "clearly better than BATNA" from "marginally better than BATNA"; it is tunable based on MVP observations.

If no settlement meets the threshold (or no individually rational settlement exists at all), the mediator proceeds to Phase 2.

### 3.4 Phase 2: Issue expansion

The mediator generates up to five candidate issues not explicitly raised by either party but plausibly valued by both. Each candidate must be grounded in specific information the mediator has received: a party's stated priorities, their dispute context, or both. Candidates generated without such grounding are rejected.

For each candidate, the mediator produces a neutral description and a rationale for why each party might value it. These are transmitted to each delegate, which in turn presents the candidate to its principal. The principal responds with an interest level (not interested / somewhat interested / very interested) and, if interested, a rough magnitude of valuation.

Candidates where both principals report non-trivial interest are added to the issue schema. Candidates where only one party reports interest are dropped. Candidates where neither party reports interest are discarded.

After expansion, Phase 1 re-runs with the expanded issue space.

Phase 2 can run at most twice per session.

### 3.5 Phase 3: Proposal and ratification

Once a settlement has been selected, the mediator:
1. Generates user-facing rationale at the joint-principle level (Section 8)
2. Generates a settlement agreement document (Section 10)
3. Transmits both to each delegate
4. Each delegate presents the proposal and rationale to its principal synchronously (both principals see the proposal at the same time, to avoid first-mover effects)

Each principal then:
- **Accepts**: the session moves to completion
- **Rejects with reasoning**: the rejection is processed per Section 9
- **Terminates the process**: the session ends as an impasse

### 3.6 Completion

If both principals accept, the session is complete. Each receives:
- The settlement agreement document (ready for signing)
- A confirmation that the document becomes legally binding only when signed by both parties
- Instructions on next steps (signing, implementation)

### 3.7 Termination

A session terminates in one of three states:

- **Success**: Both principals accept a proposed settlement. Output is the settlement agreement document.
- **Impasse**: Both principals have engaged, and after up to three rounds of proposal-and-revision within each phase, no mutually acceptable settlement has been found. Output is an impasse notice describing what was tried and what each party's likely next steps are (with honest cost and duration estimates for escalation options).
- **Stall**: One or both principals have not completed their part of the process within the session's time bounds. After three reminders over a configurable period (default: 72 hours), the session is closed as stalled. Output is a stall notice to the engaged party describing the state.

Each termination state produces a specific user-facing artefact (Section 11).

## 4. BATNA elicitation

### 4.1 Purpose

BATNA (Best Alternative To a Negotiated Agreement) is the value a principal assigns to the state of not reaching a settlement through this system. It anchors Nash bargaining and determines whether settlements are individually rational. Poorly elicited BATNAs produce poor settlements.

### 4.2 Protocol

BATNA elicitation is semi-structured. The delegate asks the principal to identify escalation options. For each option, the delegate asks:
- Approximate financial cost (solicitor fees, court fees, staff time at monetised rates)
- Approximate duration in months
- Estimated probability of success (winning the case)
- Estimated probability of collecting in full if successful
- Any non-financial costs (stress, time, relationship damage, reputational cost)

If the principal does not know or cannot estimate a value, they may request the delegate provide an estimate. The delegate then provides a range (low/likely/high) for that parameter based on typical values for the dispute type, and the principal confirms or adjusts.

### 4.3 BATNA value computation

The expected value of the BATNA is computed classically:

```
expected_net_recovery = (disputed_amount × P(success) × P(collection))
                       − escalation_costs
                       − monetised_time_costs
                       − monetised_non_financial_costs
```

The result is the principal's BATNA utility, expressed in the same currency units as settlement outcomes.

### 4.4 Asymmetry

Each party's BATNA is computed independently. Party A (typically claimant) and Party B (typically respondent) have different escalation options, cost structures, and probabilities. The system does not assume symmetry.

### 4.5 Validation

The computed BATNA is presented back to the principal with the reasoning shown. The principal may accept, adjust any input, or override the final value. Overrides are logged.

## 5. Preference elicitation and validation

### 5.1 Issue identification

The delegate identifies the issues at stake by interviewing the principal about the dispute and allowing the principal to raise any matters they consider relevant. Issues are classified as continuous (ranges, such as payment amount) or discrete (finite options, such as whether a reference letter is included).

For the MVP, all issues are discretised. Continuous issues are converted to stepped grids (e.g., payment amount from £0 to £20,000 in £500 increments).

### 5.2 Utility function construction

For each issue, the delegate elicits:
- The principal's preferred direction (higher or lower, or which discrete value)
- The relative importance of this issue to the principal (on a weighted scale summing to 1 across all issues)
- The reservation value (below which the principal would reject settlement on this issue alone)

The output is a structured utility object of the form:

```json
{
  "issues": {
    "payment_amount": {
      "type": "discrete",
      "domain": [0, 500, 1000, "...", 20000],
      "weight": 0.55,
      "value_map": {"0": 0.0, "500": 0.025, "...": "...", "20000": 1.0},
      "reservation_value": 14000
    },
    "payment_timeline": { }
  }
}
```

Utility for a given settlement is computed as the weighted sum of value_map entries across all issues.

### 5.3 Validation by scenario testing

After initial elicitation, the delegate presents the principal with 3-5 pairwise scenario comparisons based on the utility function. For example: "Given what you've told me, you'd prefer Settlement A (£15,000 paid over 30 days, no reference letter) to Settlement B (£16,000 paid over 90 days, with reference letter). Does that match your intuition?"

If the principal confirms, the validation passes. If the principal disagrees, the delegate identifies the implication (the utility function as stated implies the preference reported to the principal), and asks the principal to reconcile. The principal may:
- Adjust weights on specific issues
- Adjust value maps within issues
- Reconsider the reported preference

The validation iterates until the principal is satisfied that the utility function matches their intuition on the scenarios tested, or until three validation rounds have completed (whichever comes first).

### 5.4 Utility updates during the session

Preferences may change during the session if:
- The principal reconsiders after seeing a proposal
- Phase 2 introduces new issues
- The principal rejects a proposal with reasoning that implies a different utility

Utility updates are logged. They are treated as legitimate preference refinement, not as strategic misrepresentation, for the MVP.

## 6. Information firewall

### 6.1 Principle

The mediator is the only component that receives private information from both parties. No delegate receives any of the other party's private information at any point. This is enforced at the code level (a delegate object cannot access any attribute of the other delegate object or of the mediator's private-to-other-party data) and verified by automated testing.

### 6.2 What is private

The following are treated as private per party:
- Utility function weights and value maps
- Reservation values
- BATNA inputs and computed BATNA value
- Raw dispute statements (facts as narrated by the principal)
- Principal-delegate conversation content

### 6.3 What is shareable through the mediator

The mediator may transmit to a delegate information that has been approved for sharing:
- Proposed settlement terms
- Joint-principle rationale (Section 8)
- Candidate issues for Phase 2 (neutral description; no information about the other party's valuations)
- Whether the other party expressed interest in a candidate issue (but not the magnitude)

### 6.4 Verification

Automated tests verify that:
- Delegate A's accessible state contains no references to Delegate B's private data
- Mediator rationale output contains no values that match B's private reservation values, BATNA inputs, or weight magnitudes
- Session logs can be audited for leakage without revealing leaked content (structured logging with privacy tags)

Firewall test failures are treated as critical bugs and block merges.

## 7. Mediator decision logic

### 7.1 Input

The mediator receives:
- Two structured utility objects (one per party)
- Two BATNA values (one per party, from computation in Section 4)
- Optionally: an expanded issue schema from Phase 2

### 7.2 Computation

```
1. Enumerate the settlement grid (Cartesian product of issue domains)
2. For each settlement s, compute utility_A(s) and utility_B(s)
3. Filter to {s : utility_A(s) >= BATNA_A AND utility_B(s) >= BATNA_B}
   → individually_rational_set
4. Filter individually_rational_set to Pareto-efficient settlements
   → pareto_set
5. If pareto_set is empty: return NO_SETTLEMENT
6. Otherwise, select s* = argmax(pareto_set,
                                 (utility_A(s) - BATNA_A) * (utility_B(s) - BATNA_B))
7. If the utility gain for either party is less than 20% of their
   stated preference range: flag for Phase 2 expansion
8. Return s* and its decision record
```

### 7.3 Decision record

Every mediator decision produces a structured record containing:
- Full inputs (utilities, BATNAs, issue schema)
- Pareto frontier (as a list of settlements)
- Selected settlement
- Nash product value at selected settlement
- Sensitivity: how much the selected settlement changes under ±10% perturbation of each party's weights

This record is stored for audit. It is not shown to principals directly. A subset of information is used to generate user-facing rationale per Section 8.

### 7.4 Sensitivity analysis

After selecting s*, the mediator perturbs each party's weights by ±10% on each issue and checks whether s* changes. If the selected settlement is highly sensitive (changes under small perturbations), the mediator flags the result for re-validation: the delegate is asked to re-verify the relevant weights with the principal before the proposal is finalised.

## 8. Rationale generation

### 8.1 Level: joint-principle

The user-facing rationale is produced at the joint-principle level. This means:

- **Permitted**: "Both parties valued [issue X]" (mutual valuation is shareable)
- **Permitted**: "The proposed payment amount sits within both parties' acceptable ranges" (existence of acceptability, not values)
- **Permitted**: "The reference letter was added because it was valued by both parties" (expansion rationale)
- **Prohibited**: "The other party was willing to accept anything above £X" (specific reservation value)
- **Prohibited**: "The other party's BATNA is weaker than yours" (BATNA comparison)
- **Prohibited**: "The other party weighted payment timeline at 0.3" (specific weight)

### 8.2 Structure

The rationale has three components:

1. **Settlement summary**: plain-language description of what is being proposed.
2. **Why this**: a brief explanation of the principle behind the selection. For the MVP: "This settlement was selected by searching for the proposal that produces the greatest mutual benefit relative to what each party would otherwise face by escalating. Both parties prefer this settlement to their respective alternatives."
3. **Issue-level rationale**: for each issue in the settlement, a sentence on why the value was chosen. At joint-principle level.

### 8.3 Generation

The LLM generates the rationale from the decision record, constrained by a structured prompt that enforces the permitted/prohibited distinctions. The output is verified by a downstream filter that checks for prohibited content types (specific numeric values that match the other party's private data, for instance).

## 9. Rejection handling

### 9.1 Process

When a principal rejects a proposed settlement, their delegate elicits a rejection reason. The reason must include:
- A category (selected from: payment_amount, timeline, specific_clause, overall_unacceptable, other)
- A free-text explanation

### 9.2 Interpretation

A rejection with reasoning is interpreted as a refinement of the principal's utility function. For example, "the payment amount is too low" implies a higher reservation value on payment_amount than was originally stated. The delegate updates the utility function accordingly (asking the principal for the new reservation value if needed), and the mediator re-runs optimisation.

### 9.3 Cap

Each party may reject up to 3 times per session. After 3 rejections from the same party without reaching agreement, the session terminates as impasse.

### 9.4 Asymmetric rejection

If Party A accepts a proposal and Party B rejects, the session does not terminate immediately; the mediator re-optimises based on B's revised utility and re-proposes. Party A's prior acceptance does not carry forward: they re-review the revised proposal.

## 10. Settlement agreement output

### 10.1 Format

A markdown document produced from a template. The template includes:
- Parties (names, company names if applicable)
- Brief statement of the dispute
- Agreed settlement terms (itemised by issue)
- Mutual release of future claims related to this dispute
- Confidentiality clause (if agreed)
- Signature block
- Explicit statement that the document becomes legally binding only when signed by both parties

### 10.2 Example structure

```
SETTLEMENT AGREEMENT

Between: [Party A name], of [address]
And: [Party B name], of [address]

Regarding: [one-sentence dispute summary]

The parties agree to settle this matter on the following terms:

1. Payment: Party B shall pay Party A the sum of £[amount]
   by [date].
2. Delivery: [if applicable]
3. [Other agreed clauses]
4. Mutual release: Upon receipt of payment in full, neither
   party shall make any further claim against the other
   arising from this matter.
5. [Confidentiality if agreed]

This agreement becomes legally binding when signed by both
parties. Until then, it is a proposed settlement only.

Signed: _______________  Date: __________  (Party A)
Signed: _______________  Date: __________  (Party B)
```

### 10.3 Delivery

The document is generated at session completion and made available to both parties. Signing is out of scope for the MVP; the document is delivered as a downloadable markdown file (and optionally PDF).

## 11. Termination artefacts

### 11.1 Success

Artefact: the settlement agreement document. Additional: brief explanation of next steps (both parties sign, each retains a copy, etc.).

### 11.2 Impasse

Artefact: a summary of the mediation attempt, including:
- What was attempted
- Why no settlement was reached (in joint-principle terms)
- Each party's options for escalation, with honest cost and duration estimates
- No pressure to retry the system

### 11.3 Stall

Artefact: a summary of the state, including:
- What was completed
- Which party has not responded
- How many reminders were sent
- Suggestions for the responsive party (wait, nudge through their own channels, treat as walk-away)

## 12. Trust and auditability

### 12.1 Logging

Every material event is logged. Events include:
- LLM calls (input, output, model version, timestamp)
- Preference updates (before, after, trigger)
- Mediator decisions (full decision record per 7.3)
- Firewall checks (pass/fail per interaction)
- User acceptances, rejections, and ratifications

Logs are structured (JSON) with privacy tags so that private content can be excluded from audit queries.

### 12.2 Data retention

For the MVP:
- Private preference data is retained for the duration of the session only, then deleted.
- Settlement documents are retained for 30 days after session completion, then deleted (parties may download and keep their own copies).
- Decision records and logs are retained for 90 days for debugging, with all private data redacted after session completion.

Users are informed of this policy before starting.

### 12.3 Firewall enforcement

Covered in Section 6.4. Firewall enforcement is treated as a correctness property, not a feature.

## 13. File and module structure

Suggested structure for the codebase. Actual organisation is at the discretion of the implementer (Claude Code).

```
/src
  delegate.py            # Delegate class: elicitation, validation,
                         # mediator interface, principal interface
  mediator.py            # Mediator class: optimisation, proposal,
                         # rationale generation, issue expansion
  principal.py           # Principal interaction (CLI stub for MVP)
  utility.py             # Utility function representation and computation
  batna.py               # BATNA elicitation and computation
  nash.py                # Nash bargaining and Pareto filtering
  issue_expansion.py     # Phase 2 candidate generation and verification
  session.py             # Session state, persistence, phase management
  settlement.py          # Settlement document generation
  firewall.py            # Information firewall enforcement and testing

/prompts
  delegate_elicit.md     # System prompt for delegate during elicitation
  delegate_validate.md   # Scenario validation prompt
  delegate_batna.md      # BATNA elicitation prompt
  mediator_expand.md     # Issue expansion generation prompt
  mediator_rationale.md  # Rationale generation prompt

/scenarios
  sme_payment.py         # SME-to-SME payment dispute scenario

/tests
  test_nash.py           # Nash bargaining correctness on known cases
  test_firewall.py       # Information firewall enforcement
  test_scenario.py       # End-to-end on SME payment scenario
  test_sensitivity.py    # Sensitivity analysis tests

/logs
  (generated at runtime; not checked in)

SPEC.md                  # This document
README.md                # Setup and usage instructions
pyproject.toml           # Dependencies
```

## 14. Implementation notes for Claude Code

### 14.1 Core principles

Use the Anthropic SDK directly for LLM calls. Do not use higher-level agent frameworks (LangChain, LangGraph, AutoGen, CrewAI, Semantic Kernel, etc.).

Rationale for no agent frameworks:
- The system's correctness-critical components (information firewall, Nash bargaining, Pareto filtering, sensitivity analysis) are classical Python operations that should be plain code for auditability and testability.
- Agent frameworks assume LLM-as-primary-reasoner architectures. This system inverts that: classical code is the primary reasoner on the critical path, and the LLM is a component used for specific natural-language subtasks.
- Firewall enforcement is easier to verify without framework-provided shared state, memory, or tool abstractions in the way.
- Plain Python stack traces and logs are easier to debug and explain to non-technical viewers (academics, investors, potential customers).
- Abstraction overhead from frameworks is not justified for an MVP of this scope.

Pydantic for structured LLM input/output validation is encouraged. `asyncio` is fine if concurrent delegate elicitation is needed.

Other core principles:
- One Claude call per LLM-driven step. Structured JSON output enforced via prompt and validated on receipt.
- Build end-to-end first with simplified stubs, then deepen each component. The first working run should go all the way through with hardcoded scenarios; polish follows.
- Every material operation produces a log entry. Logging is not optional.
- Assertion-based firewall enforcement: private fields are inaccessible from the other delegate's scope, verified by runtime assertion and unit test.

### 14.2 Dependencies

- `anthropic` (SDK)
- `pydantic` (data validation)
- `pytest` (testing)
- Standard library for everything else

### 14.3 Determinism requirements

- Nash bargaining and Pareto filtering are deterministic (pure Python).
- LLM calls set `temperature` to a low value (0.2 or lower) but are not expected to be fully deterministic. Validation and downstream filtering handle LLM variance.

### 14.4 Session persistence

Session state is serialised to JSON and written to disk after every material update. A session can be resumed from disk if interrupted. For the MVP, this means:
- Each session has a unique ID
- Session state is written to `./sessions/{session_id}.json`
- On startup, if a session_id is provided, the session is loaded from disk

### 14.5 Build order

Prioritise implementation in this order. This means the hardest-to-test components (LLM-driven) sit on top of a fully tested classical core.

1. Scenario and utility representation (`utility.py`, `scenarios/sme_payment.py`)
2. Nash bargaining and Pareto filtering (`nash.py`) with unit tests on known cases
3. Firewall-enforced delegate and mediator skeletons (`delegate.py`, `mediator.py`, `firewall.py`) with firewall tests
4. BATNA elicitation and computation (`batna.py`)
5. LLM-driven preference elicitation and validation
6. Mediator decision logic with sensitivity analysis
7. Issue expansion (Phase 2)
8. Rationale generation with filtering
9. Settlement document generation
10. Session persistence and termination handling

## 15. MVP scenario: SME-to-SME payment dispute

### 15.1 Setup

Party A is a small consultancy (5-10 people) that invoiced Party B for £18,000 for a completed project. Party B, a mid-sized business, has paid £6,000 and is withholding £12,000, claiming the final deliverables had scope issues.

Party A has worked with Party B for 18 months on a retainer basis. The retainer continues in principle but has been effectively paused by the dispute.

### 15.2 Stated issues

1. **Final payment amount** (continuous, discretised): £0 to £12,000 in £500 steps.
2. **Payment timeline** (discrete): immediate, 30 days, 60 days, 90 days.
3. **Interest on unpaid amount** (discrete): none, statutory rate from due date, negotiated rate.
4. **Written release** (discrete): yes / no.

### 15.3 Latent issues the system should be able to discover (Phase 2 candidates)

- Continued trading relationship (resume retainer, modified retainer, terminate)
- Written acknowledgement of delivery quality
- Reference or testimonial for Party A
- Mutual non-disparagement
- Referral commitment
- Payment schedule (lump sum vs staged)

### 15.4 Each party's rough private position

(For scenario construction only; not visible in the system.)

**Party A**:
- Prefers full payment but would accept £9,500 to settle quickly
- Values ongoing retainer (worth ~£30,000/year)
- Would trade payment reduction for reference letter and continued trading
- BATNA: small claims court (likely win, but 6-9 months, and Party A needs cash flow sooner)

**Party B**:
- Genuinely disputes scope but acknowledges some work was done
- Worth settling for £7,500-£9,000 to avoid escalation
- Values discretion (non-disparagement) because of commercial reputation
- Would consider continuing retainer on modified terms
- BATNA: defend in small claims, significant cost in solicitor time

### 15.5 Expected demonstration

A successful MVP run on this scenario:
1. Elicits both parties' positions through structured interviews
2. Phase 1 finds no settlement that exceeds both BATNAs by 20% (payment amount alone creates a gap)
3. Phase 2 generates candidates: "continued retainer", "reference letter", "mutual non-disparagement"
4. Both parties confirm interest in continued retainer (high value to both) and mutual non-disparagement (moderate value to both)
5. Phase 1 re-runs with the expanded space and finds: payment of £8,500 within 30 days, statutory interest waived, reference letter provided, retainer resumed on modified terms (90-day notice period added), mutual non-disparagement
6. Rationale produced at joint-principle level
7. Both parties review and accept
8. Settlement document generated

This demonstrates that the architecture can produce value-creating settlements that neither party would have found on their own.

## 16. Success criteria for MVP

The MVP is a success if all of the following hold:

1. The SME payment dispute scenario runs end-to-end without human intervention after initial inputs.
2. The proposed settlement is verifiably:
   - Individually rational for both parties (exceeds both BATNAs)
   - Pareto-efficient within the final issue space
   - The Nash bargaining optimum within the Pareto set
3. The information firewall is verified by automated test: no private data from one party is accessible to the other's delegate, and no private data leaks into the rationale.
4. Phase 2 issue expansion triggers appropriately and produces candidate issues grounded in private preference data.
5. Sensitivity analysis produces stable results (the selected settlement does not flip under ±10% weight perturbation in the majority of test cases).
6. The same scenario with varied starting preferences produces varied, plausible settlements.
7. A settlement agreement document is generated in readable markdown.
8. Session state persists correctly and sessions can be resumed.
9. Logs are produced for every material operation and can be inspected.

## 17. Known limitations and non-goals

The MVP is explicitly not:
- A production system
- Legally binding (output is a proposal; signing happens outside the system)
- Validated with real users (uses simulated principals for the demonstration; real-user validation is a subsequent step)
- Tested across dispute types (only the SME payment scenario)
- Hardened against adversarial input
- Scalable beyond single-session, single-dispute interaction
- A finished product

## 18. Open questions

The following are explicitly unresolved and flagged for future work:

1. **Two-sided adoption mechanics**: how to reliably get both parties to engage when only one has sought out the tool.
2. **BATNA calibration accuracy**: the estimates in Section 4 are semi-structured; production systems may need empirical calibration against observed escalation outcomes.
3. **Phase 2 invocation threshold**: the 20% heuristic is initial; correct threshold depends on observed user behaviour.
4. **Rejection handling sophistication**: the MVP treats rejection reasons as utility updates; more nuanced interpretations (e.g., detecting strategic rejection vs genuine preference change) are future work.
5. **Rationale filtering precision**: the prohibited/permitted distinctions in Section 8 are at joint-principle level; edge cases will need real-session experience to refine.
6. **Multi-party generalisation**: the architecture is two-party by design; extension to three or more parties requires substantial additional specification.
7. **Cross-jurisdictional disputes**: MVP assumes single-jurisdiction (UK) parties; cross-border introduces legal and practical complexity.

## 19. Document status

Version: 1.0 (MVP specification)
Date: 23 April 2026
Scope: Architecture and behaviour specification for MVP build.
Not covered: Product strategy, go-to-market, commercial model, UI design, regulatory/legal analysis.
