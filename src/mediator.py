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
from src.issue_expansion import Candidate, generate_candidates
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


InterestResolver = Callable[["Candidate"], dict[Party, dict]]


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

    def _augment_utility_with_candidate(
        self,
        utility: UtilityFunction,
        candidate: Candidate,
        worth_pence: int,
    ) -> UtilityFunction:
        """Return a new UtilityFunction with `candidate` appended as a derived issue.

        Domain is the candidate's proposed_domain. value_map: worst outcome (first)
        = 0, best outcome (last) = `worth_pence`, any intermediate values interpolate
        linearly and are rounded to integer pence. Reservation value = 0.
        """
        n = len(candidate.proposed_domain)
        if n < 2:
            raise ValueError(f"Candidate {candidate.issue_name} needs >=2 domain values")
        vm_entries: dict[str, int] = {}
        for idx, outcome in enumerate(candidate.proposed_domain):
            vm_entries[outcome] = int(round(worth_pence * (idx / (n - 1))))
        new_issue = IssueDefinition(
            name=candidate.issue_name,
            type=IssueType.DERIVED,
            domain=[OutcomeValue.from_raw(v) for v in candidate.proposed_domain],
            value_map=ValueMap(entries=vm_entries),
            reservation_value_pence=0,
        )
        return UtilityFunction(issues=[*utility.issues, new_issue])

    def _projected_grid_size(self, extra_issues: list[Candidate]) -> int:
        """How large would the grid be if every `extra_issues` were accepted?"""
        assert self._u_a is not None
        size = 1
        for issue in self._issues_for_enumeration():
            size *= len(issue.domain)
        for cand in extra_issues:
            size *= len(cand.proposed_domain)
        return size

    def run_phase_2(
        self,
        expansion_client: RoleClient,
        interest_resolver: InterestResolver,
        mediator_summary_a: dict | None = None,
        mediator_summary_b: dict | None = None,
    ) -> DecisionRecord:
        """Generate candidates, poll bilateral interest, fold accepted ones into
        PER-PARTY utility functions, then re-run Phase 1.

        Enforces:
          - MAX_PHASE2_ROUNDS rounds per session (SPEC §3.4 / D6)
          - Grid-budget cap (addendum §6)
        """
        if not self.both_submitted():
            raise RuntimeError("Cannot run Phase 2: not both delegates submitted")
        if self._phase2_rounds_used >= MAX_PHASE2_ROUNDS:
            raise RuntimeError(
                f"Phase 2 already run {MAX_PHASE2_ROUNDS} times; cap reached"
            )
        assert self._u_a is not None and self._u_b is not None

        summary_a = mediator_summary_a if mediator_summary_a is not None else self._submissions[Party.A].utility_json
        summary_b = mediator_summary_b if mediator_summary_b is not None else self._submissions[Party.B].utility_json

        candidates = generate_candidates(
            client=expansion_client,
            party_a_summary=summary_a,
            party_b_summary=summary_b,
        )

        accepted_candidates: list[Candidate] = []
        interests: dict[str, dict[Party, dict]] = {}
        for candidate in candidates:
            interest = interest_resolver(candidate)
            i_a = interest.get(Party.A, {"interested": False, "worth_pence": 0})
            i_b = interest.get(Party.B, {"interested": False, "worth_pence": 0})
            if not (i_a.get("interested") and i_b.get("interested")):
                continue  # bilateral interest required
            if self._projected_grid_size(accepted_candidates + [candidate]) > DEFAULT_GRID_BUDGET:
                continue   # grid-budget check
            accepted_candidates.append(candidate)
            interests[candidate.issue_name] = interest

        for candidate in accepted_candidates:
            worth_a = int(interests[candidate.issue_name][Party.A]["worth_pence"])
            worth_b = int(interests[candidate.issue_name][Party.B]["worth_pence"])
            self._u_a = self._augment_utility_with_candidate(self._u_a, candidate, worth_a)
            self._u_b = self._augment_utility_with_candidate(self._u_b, candidate, worth_b)

        self._phase2_rounds_used += 1
        return self.run_phase_1()
