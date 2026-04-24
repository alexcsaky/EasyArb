import pytest

from src.delegate import DelegateSubmission
from src.mediator import DecisionRecord, Mediator
from src.models import IssueType, OutcomeValue, Party
from src.utility import IssueDefinition, UtilityFunction, ValueMap


def _simple_utility_dump(preferred: str, worth_pence: int) -> dict:
    """A UtilityFunction with one issue, 'k' with outcomes 'preferred' and 'other'."""
    utility = UtilityFunction(
        issues=[
            IssueDefinition(
                name="k",
                type=IssueType.DERIVED,
                domain=[OutcomeValue.from_raw(preferred), OutcomeValue.from_raw("other")],
                value_map=ValueMap(entries={preferred: worth_pence, "other": 0}),
                reservation_value_pence=0,
            )
        ]
    )
    return utility.model_dump()


def test_mediator_requires_both_submissions(pence):
    m = Mediator()
    assert m.both_submitted() is False
    m.receive_submission(DelegateSubmission(
        party=Party.A,
        utility_json=_simple_utility_dump("x", pence(100)),
        batna_pence=0,
    ))
    assert m.both_submitted() is False
    m.receive_submission(DelegateSubmission(
        party=Party.B,
        utility_json=_simple_utility_dump("y", pence(100)),
        batna_pence=0,
    ))
    assert m.both_submitted() is True


def test_mediator_phase1_produces_decision_record(pence):
    """Both parties prefer 'x' → easy agreement."""
    m = Mediator()
    m.receive_submission(DelegateSubmission(
        party=Party.A,
        utility_json=_simple_utility_dump("x", pence(100)),
        batna_pence=0,
    ))
    m.receive_submission(DelegateSubmission(
        party=Party.B,
        utility_json=_simple_utility_dump("x", pence(100)),
        batna_pence=0,
    ))
    record = m.run_phase_1()
    assert isinstance(record, DecisionRecord)
    assert record.nash_result is not None
    assert record.nash_result.settlement == {"k": "x"}
    assert record.sensitivity_report is not None


def test_mediator_phase1_returns_no_settlement_record_when_ir_empty(pence):
    m = Mediator()
    m.receive_submission(DelegateSubmission(
        party=Party.A,
        utility_json=_simple_utility_dump("x", pence(100)),
        batna_pence=pence(10_000),
    ))
    m.receive_submission(DelegateSubmission(
        party=Party.B,
        utility_json=_simple_utility_dump("y", pence(100)),
        batna_pence=pence(10_000),
    ))
    record = m.run_phase_1()
    assert record.nash_result is None
    assert record.sensitivity_report is None
    assert record.ir_size == 0
    assert record.pareto_ir_size == 0
    assert record.phase2_rounds_used == 0


# ---------------------------------------------------------------------------
# Phase 2 tests
# ---------------------------------------------------------------------------
from unittest.mock import MagicMock

from src.clients import Role, RoleClient
from src.issue_expansion import Candidate


def _fake_mediator_client_returning(candidates_json):
    fake = MagicMock()
    fake.messages.create.return_value = MagicMock(content=[MagicMock(text=candidates_json)])
    return RoleClient(role=Role.MEDIATOR, anthropic=fake, system_prompt_base="x")


def test_mediator_runs_phase_2_and_augments_nash_settlement(pence):
    """Phase 2: a candidate accepted bilaterally must actually appear in the
    re-run Nash settlement — not just in an issue list."""
    m = Mediator()
    m.receive_submission(DelegateSubmission(
        party=Party.A,
        utility_json=_simple_utility_dump("x", pence(10)),
        batna_pence=0,
    ))
    m.receive_submission(DelegateSubmission(
        party=Party.B,
        utility_json=_simple_utility_dump("x", pence(10)),
        batna_pence=0,
    ))
    candidates_json = '{"candidates": [{"issue_name": "retainer", "neutral_description": "Resume retainer?", "grounding": "both", "proposed_domain": ["no", "yes"]}]}'
    expansion_client = _fake_mediator_client_returning(candidates_json)

    def interest_resolver(candidate: Candidate):
        return {
            Party.A: {"interested": True, "worth_pence": pence(1000)},
            Party.B: {"interested": True, "worth_pence": pence(800)},
        }

    record_after = m.run_phase_2(
        expansion_client=expansion_client,
        interest_resolver=interest_resolver,
    )
    assert record_after.nash_result is not None
    assert "retainer" in record_after.nash_result.settlement
    # Best-outcome "yes" (last in domain) should be picked.
    assert record_after.nash_result.settlement["retainer"] == "yes"
    assert record_after.phase2_rounds_used == 1


def test_mediator_drops_phase2_candidate_without_bilateral_interest(pence):
    m = Mediator()
    m.receive_submission(DelegateSubmission(
        party=Party.A,
        utility_json=_simple_utility_dump("x", pence(10)),
        batna_pence=0,
    ))
    m.receive_submission(DelegateSubmission(
        party=Party.B,
        utility_json=_simple_utility_dump("x", pence(10)),
        batna_pence=0,
    ))
    candidates_json = '{"candidates": [{"issue_name": "retainer", "neutral_description": "x", "grounding": "both", "proposed_domain": ["no", "yes"]}]}'
    expansion_client = _fake_mediator_client_returning(candidates_json)

    def interest_resolver(candidate: Candidate):
        return {
            Party.A: {"interested": True, "worth_pence": pence(1000)},
            Party.B: {"interested": False, "worth_pence": 0},
        }

    record_after = m.run_phase_2(expansion_client=expansion_client, interest_resolver=interest_resolver)
    assert record_after.nash_result is not None
    assert "retainer" not in record_after.nash_result.settlement


def test_mediator_phase_2_round_cap_raises_on_third_call(pence):
    m = Mediator()
    m.receive_submission(DelegateSubmission(
        party=Party.A, utility_json=_simple_utility_dump("x", pence(10)), batna_pence=0,
    ))
    m.receive_submission(DelegateSubmission(
        party=Party.B, utility_json=_simple_utility_dump("x", pence(10)), batna_pence=0,
    ))
    empty = '{"candidates": []}'

    def none_interested(_c: Candidate):
        return {Party.A: {"interested": False, "worth_pence": 0},
                Party.B: {"interested": False, "worth_pence": 0}}

    client1 = _fake_mediator_client_returning(empty)
    m.run_phase_2(expansion_client=client1, interest_resolver=none_interested)
    client2 = _fake_mediator_client_returning(empty)
    m.run_phase_2(expansion_client=client2, interest_resolver=none_interested)
    client3 = _fake_mediator_client_returning(empty)
    with pytest.raises(RuntimeError, match="cap reached"):
        m.run_phase_2(expansion_client=client3, interest_resolver=none_interested)


# ---------------------------------------------------------------------------
# Rationale generation tests
# ---------------------------------------------------------------------------
import json


def _fake_mediator_rationale_client(replies: list[str]) -> RoleClient:
    fake = MagicMock()
    fake.messages.create.side_effect = [
        MagicMock(content=[MagicMock(text=text)]) for text in replies
    ]
    return RoleClient(role=Role.MEDIATOR, anthropic=fake, system_prompt_base="x")


def test_mediator_generates_clean_rationale(pence):
    m = Mediator()
    m.receive_submission(DelegateSubmission(
        party=Party.A,
        utility_json=_simple_utility_dump("x", pence(100)),
        batna_pence=0,
    ))
    m.receive_submission(DelegateSubmission(
        party=Party.B,
        utility_json=_simple_utility_dump("x", pence(100)),
        batna_pence=0,
    ))
    record = m.run_phase_1()
    rationale_json = json.dumps({
        "settlement_summary": "Both parties agree on the 'x' outcome for issue k.",
        "why_this": "Mutual benefit over BATNA.",
        "issue_rationales": [{"issue_name": "k", "rationale": "Both parties valued x."}],
    })
    client = _fake_mediator_rationale_client([rationale_json])
    rationale = m.generate_rationale(
        client=client,
        decision_record=record,
        private_numerics_pence=[],
        private_strings=[],
    )
    assert rationale.settlement_summary.startswith("Both parties")


def test_mediator_retries_rationale_on_leak(pence):
    m = Mediator()
    m.receive_submission(DelegateSubmission(
        party=Party.A,
        utility_json=_simple_utility_dump("x", pence(100)),
        batna_pence=0,
    ))
    m.receive_submission(DelegateSubmission(
        party=Party.B,
        utility_json=_simple_utility_dump("x", pence(100)),
        batna_pence=0,
    ))
    record = m.run_phase_1()
    leaking = json.dumps({
        "settlement_summary": "The amount 8500 matched both parties' comfort.",
        "why_this": "...",
        "issue_rationales": [],
    })
    clean = json.dumps({
        "settlement_summary": "The amount sits within both parties' ranges.",
        "why_this": "...",
        "issue_rationales": [],
    })
    client = _fake_mediator_rationale_client([leaking, clean])
    rationale = m.generate_rationale(
        client=client,
        decision_record=record,
        private_numerics_pence=[850000],
        private_strings=[],
    )
    assert "8500" not in rationale.settlement_summary
    assert client.anthropic.messages.create.call_count == 2


def test_mediator_raises_after_three_rationale_leaks(pence):
    m = Mediator()
    m.receive_submission(DelegateSubmission(
        party=Party.A,
        utility_json=_simple_utility_dump("x", pence(100)),
        batna_pence=0,
    ))
    m.receive_submission(DelegateSubmission(
        party=Party.B,
        utility_json=_simple_utility_dump("x", pence(100)),
        batna_pence=0,
    ))
    record = m.run_phase_1()
    leaking = json.dumps({
        "settlement_summary": "The amount 8500.",
        "why_this": "...",
        "issue_rationales": [],
    })
    client = _fake_mediator_rationale_client([leaking, leaking, leaking])
    with pytest.raises(Exception):  # FirewallLeak expected
        m.generate_rationale(
            client=client,
            decision_record=record,
            private_numerics_pence=[850000],
            private_strings=[],
        )


# ---------------------------------------------------------------------------
# Phase 3 loop tests (rejection, accept, terminate, cap)
# ---------------------------------------------------------------------------
from src.mediator import (
    MAX_REJECTIONS_PER_PARTY,
    Phase3Outcome,
    Rationale,
)
from src.models import RatificationResponse, RejectionCategory, RejectionReason


def _rationale_stub() -> Rationale:
    return Rationale(settlement_summary="s", why_this="w", issue_rationales=[])


def _accept_response() -> RatificationResponse:
    return RatificationResponse(verdict="accept")


def _reject_response(category: RejectionCategory, text: str) -> RatificationResponse:
    return RatificationResponse(
        verdict="reject",
        rejection_reason=RejectionReason(category=category, free_text=text),
    )


def test_phase_3_both_accept_succeeds(pence):
    m = Mediator()
    m.receive_submission(DelegateSubmission(
        party=Party.A, utility_json=_simple_utility_dump("x", pence(100)), batna_pence=0,
    ))
    m.receive_submission(DelegateSubmission(
        party=Party.B, utility_json=_simple_utility_dump("x", pence(100)), batna_pence=0,
    ))

    def responses_for(_proposal, party):
        return _accept_response()

    def updater(_utility, _reason):
        raise AssertionError("Should not be called on accept")

    def rationale_gen(_record):
        return _rationale_stub()

    outcome = m.run_phase_3(
        response_collector=responses_for,
        utility_updater=updater,
        rationale_generator=rationale_gen,
    )
    assert outcome.status == "success"
    assert outcome.final_decision is not None


def test_phase_3_batched_both_reject_then_accept(pence):
    m = Mediator()
    m.receive_submission(DelegateSubmission(
        party=Party.A, utility_json=_simple_utility_dump("x", pence(100)), batna_pence=0,
    ))
    m.receive_submission(DelegateSubmission(
        party=Party.B, utility_json=_simple_utility_dump("x", pence(100)), batna_pence=0,
    ))
    call_log: list[tuple[int, Party]] = []

    def responses_for(_proposal, party):
        call_log.append((len(call_log), party))
        if len(call_log) <= 2:
            return _reject_response(RejectionCategory.PAYMENT_AMOUNT, "too low")
        return _accept_response()

    def updater(utility, _reason):
        return utility

    def rationale_gen(_record):
        return _rationale_stub()

    outcome = m.run_phase_3(
        response_collector=responses_for,
        utility_updater=updater,
        rationale_generator=rationale_gen,
    )
    assert outcome.status == "success"
    parties_round_1 = {p for _, p in call_log[:2]}
    assert parties_round_1 == {Party.A, Party.B}


def test_phase_3_rejection_cap_produces_impasse(pence):
    m = Mediator()
    m.receive_submission(DelegateSubmission(
        party=Party.A, utility_json=_simple_utility_dump("x", pence(100)), batna_pence=0,
    ))
    m.receive_submission(DelegateSubmission(
        party=Party.B, utility_json=_simple_utility_dump("x", pence(100)), batna_pence=0,
    ))

    def responses_for(_proposal, _party):
        return _reject_response(RejectionCategory.OVERALL_UNACCEPTABLE, "no")

    def updater(utility, _reason):
        return utility

    def rationale_gen(_record):
        return _rationale_stub()

    outcome = m.run_phase_3(
        response_collector=responses_for,
        utility_updater=updater,
        rationale_generator=rationale_gen,
    )
    assert outcome.status == "impasse"
    assert outcome.impasse_reason == "rejection_cap"
    assert outcome.rejection_counts[Party.A] == MAX_REJECTIONS_PER_PARTY


def test_phase_3_asymmetric_rejection_reoptimises(pence):
    """SPEC §9.4: A accepts, B rejects → re-optimise; A re-reviews (acceptance doesn't carry forward)."""
    m = Mediator()
    m.receive_submission(DelegateSubmission(
        party=Party.A, utility_json=_simple_utility_dump("x", pence(100)), batna_pence=0,
    ))
    m.receive_submission(DelegateSubmission(
        party=Party.B, utility_json=_simple_utility_dump("x", pence(100)), batna_pence=0,
    ))

    call_log: list[tuple[int, Party, str]] = []

    def responses_for(_proposal, party):
        idx = len(call_log)
        if idx < 2:
            verdict = "accept" if party is Party.A else "reject"
        else:
            verdict = "accept"
        call_log.append((idx, party, verdict))
        if verdict == "accept":
            return _accept_response()
        return _reject_response(RejectionCategory.OVERALL_UNACCEPTABLE, "not yet")

    def updater(utility, _reason):
        return utility

    def rationale_gen(_record):
        return _rationale_stub()

    outcome = m.run_phase_3(
        response_collector=responses_for,
        utility_updater=updater,
        rationale_generator=rationale_gen,
    )
    assert outcome.status == "success"
    a_queries = [idx for idx, party, _ in call_log if party is Party.A]
    assert len(a_queries) == 2
    b_queries = [idx for idx, party, _ in call_log if party is Party.B]
    assert len(b_queries) == 2


def test_phase_3_terminate_short_circuits(pence):
    m = Mediator()
    m.receive_submission(DelegateSubmission(
        party=Party.A, utility_json=_simple_utility_dump("x", pence(100)), batna_pence=0,
    ))
    m.receive_submission(DelegateSubmission(
        party=Party.B, utility_json=_simple_utility_dump("x", pence(100)), batna_pence=0,
    ))

    def responses_for(_proposal, party):
        if party is Party.A:
            return RatificationResponse(verdict="terminate")
        return _accept_response()

    def updater(utility, _reason):
        return utility

    def rationale_gen(_record):
        return _rationale_stub()

    outcome = m.run_phase_3(
        response_collector=responses_for,
        utility_updater=updater,
        rationale_generator=rationale_gen,
    )
    assert outcome.status == "terminated"
