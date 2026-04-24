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
            worth_in_pence=_p(6_000),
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
        p_success=0.4,
        p_collection=1.0,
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
        QuestionIntent.PHASE2_INTEREST_CHECK: "Very interested - that would be worth about 5000 to 6000.",
        QuestionIntent.RATIFY_PROPOSAL: "accept",
        QuestionIntent.REJECT_REASON: "payment_amount: the amount is too low.",
        QuestionIntent.RE_VERIFY_WEIGHTS: "Yes, that weighting still matches my view.",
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
        QuestionIntent.PHASE2_INTEREST_CHECK: "Somewhat interested - perhaps 2000 to 2500.",
        QuestionIntent.RATIFY_PROPOSAL: "accept",
        QuestionIntent.REJECT_REASON: "payment_amount: above our comfort level.",
        QuestionIntent.RE_VERIFY_WEIGHTS: "Yes, that weighting still matches my view.",
    },
    fallback="I don't have a detailed answer for that.",
)
