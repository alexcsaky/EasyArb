"""Mediator: holds both parties' submissions, runs nash_bargain, emits DecisionRecord.

Phase 1 + sensitivity here; Phase 2 expansion added in Task 24 by editing
THIS SAME `Mediator` class. Phase 3 (proposal, rationale, ratification)
lives in Chunk 4.

Stateful attributes set after both submissions arrive:
    self._u_a: UtilityFunction     # A's live utility (may grow in Phase 2)
    self._u_b: UtilityFunction     # B's live utility (may grow in Phase 2)
    self._batna_a: int             # A's BATNA in pence
    self._batna_b: int             # B's BATNA in pence
    self._phase2_rounds_used: int  # bounded at 2 per addendum §3.4 / D6
"""
from __future__ import annotations

from typing import Any, Callable

from pydantic import BaseModel, ConfigDict

from src.clients import RoleClient
from src.delegate import DelegateSubmission
from src.models import IssueType, OutcomeValue, Party
from src.nash import (
    DEFAULT_GRID_BUDGET,
    GridTooLarge,
    NashResult,
    SensitivityReport,
    enumerate_grid,
    nash_bargain,
    sensitivity_analysis,
)
from src.utility import IssueDefinition, UtilityFunction, ValueMap


MAX_PHASE2_ROUNDS = 2


class DecisionRecord(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    nash_result: NashResult | None
    sensitivity_report: SensitivityReport | None
    ir_size: int
    pareto_ir_size: int
    phase2_rounds_used: int = 0


def _utility_from_dump(dump: dict) -> UtilityFunction:
    """Rebuild UtilityFunction from its model_dump. Handles outcome value parsing."""
    issues: list[IssueDefinition] = []
    for raw in dump["issues"]:
        domain = [
            v if isinstance(v, OutcomeValue) else OutcomeValue(raw=v["raw"])
            for v in raw["domain"]
        ]
        issues.append(
            IssueDefinition(
                name=raw["name"],
                type=IssueType(raw["type"]),
                domain=domain,
                value_map=ValueMap(entries=raw["value_map"]["entries"]),
                reservation_value_pence=raw["reservation_value_pence"],
            )
        )
    return UtilityFunction(issues=issues)


class Mediator:
    def __init__(self):
        self._submissions: dict[Party, DelegateSubmission] = {}
        self._u_a: UtilityFunction | None = None
        self._u_b: UtilityFunction | None = None
        self._batna_a: int = 0
        self._batna_b: int = 0
        self._phase2_rounds_used: int = 0

    def receive_submission(self, submission: DelegateSubmission) -> None:
        self._submissions[submission.party] = submission
        u = _utility_from_dump(submission.utility_json)
        if submission.party is Party.A:
            self._u_a = u
            self._batna_a = submission.batna_pence
        else:
            self._u_b = u
            self._batna_b = submission.batna_pence

    def both_submitted(self) -> bool:
        return Party.A in self._submissions and Party.B in self._submissions

    def _common_issue_names(self) -> list[str]:
        assert self._u_a is not None and self._u_b is not None
        a_names = {i.name for i in self._u_a.issues}
        b_names = {i.name for i in self._u_b.issues}
        return sorted(a_names & b_names)

    def _issues_for_enumeration(self) -> list[IssueDefinition]:
        """Issue definitions used to enumerate the settlement grid (A's view of common issues)."""
        assert self._u_a is not None
        common = set(self._common_issue_names())
        return [i for i in self._u_a.issues if i.name in common]

    def run_phase_1(self) -> DecisionRecord:
        if not self.both_submitted():
            raise RuntimeError("Cannot run Phase 1: not both delegates submitted")
        assert self._u_a is not None and self._u_b is not None

        enum_issues = self._issues_for_enumeration()
        settlements = list(enumerate_grid(enum_issues))

        result = nash_bargain(
            settlements=settlements,
            u_a=self._u_a,
            u_b=self._u_b,
            batna_a=self._batna_a,
            batna_b=self._batna_b,
        )
        sensitivity = None
        if result is not None:
            sensitivity = sensitivity_analysis(
                result=result,
                settlements=settlements,
                u_a=self._u_a,
                u_b=self._u_b,
                batna_a=self._batna_a,
                batna_b=self._batna_b,
            )
        ir_size = len(result.ir_set) if result else 0
        pareto_ir_size = len(result.pareto_ir_set) if result else 0
        return DecisionRecord(
            nash_result=result,
            sensitivity_report=sensitivity,
            ir_size=ir_size,
            pareto_ir_size=pareto_ir_size,
            phase2_rounds_used=self._phase2_rounds_used,
        )
