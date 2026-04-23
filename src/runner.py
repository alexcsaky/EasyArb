"""End-to-end runner for scripted scenarios.

This module wires Principal → Delegate → Mediator → Session → Settlement for
a scripted run. It is NOT the demo entrypoint (see main.py for that); it is
the glue that tests and the entrypoint both call.
"""
from __future__ import annotations

import importlib
from pathlib import Path
from typing import Callable

from pydantic import BaseModel, ConfigDict

from src.clients import Role, RoleClient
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
        source = next(i for i in scenario.ISSUES if i.name == stated.issue_name)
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
    b = persona.batna_drivers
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

    # Scripted principals (unused in this path but demonstrate wiring).
    _ = Principal(backend=ScriptedBackend(replies=scenario.SCRIPTED_REPLIES_A))
    _ = Principal(backend=ScriptedBackend(replies=scenario.SCRIPTED_REPLIES_B))

    u_a, batna_a = _build_utility_from_scripted(scenario, Party.A)
    u_b, batna_b = _build_utility_from_scripted(scenario, Party.B)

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

    if record.nash_result is not None:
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
    return _render_impasse_artefact(scenario)


def run_scripted_session_with_phase_3(
    scenario_module_name: str,
    session_id: str,
    base_dir: Path,
    mediator_anthropic_factory: Callable,
):
    """Scripted E2E including full Phase 3 loop.

    Returns a Phase3Outcome instead of a rendered string; the caller renders.
    """
    from src.mediator import Mediator, Phase3Outcome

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

    mediator_client = RoleClient(
        role=Role.MEDIATOR,
        anthropic=mediator_anthropic_factory(),
        system_prompt_base="You are the mediator.",
    )

    def responses_for(proposal, party):
        delegate = delegate_a if party is Party.A else delegate_b
        return delegate.present_proposal(proposal, principals[party])

    def rationale_gen(record):
        return mediator.generate_rationale(
            client=mediator_client,
            decision_record=record,
            private_numerics_pence=[],
            private_strings=[],
        )

    def utility_updater(utility, _reason):
        # MVP: rejection reason maps to a noop update. Parsing free-text
        # rejections into utility deltas is a post-MVP follow-up.
        return utility

    outcome = mediator.run_phase_3(
        response_collector=responses_for,
        utility_updater=utility_updater,
        rationale_generator=rationale_gen,
    )

    if outcome.status == "success":
        session.set_phase(Phase.COMPLETE)
    else:
        session.set_phase(Phase.IMPASSE)

    return outcome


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

No settlement individually rational for both parties was found after Phase 1.

## What was attempted

Both parties submitted preferences and BATNA estimates. The mediator enumerated the settlement grid, filtered to individually-rational settlements for both parties, and searched for a Nash bargaining optimum. No settlement met both parties' reservation values.

## Each party's options

{_opt(a)}
{_opt(b)}

These estimates are the parties' own; they are offered without recommendation.
"""


# ---------------------------------------------------------------------------
# Web-layer contracts (used by web/routes/mediate.py -> run_web_session)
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
