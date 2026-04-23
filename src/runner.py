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
