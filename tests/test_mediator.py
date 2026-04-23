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
