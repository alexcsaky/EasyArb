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

import json
from pathlib import Path
from typing import Callable

from pydantic import BaseModel, ConfigDict, Field

from src._parse import extract_json
from src.clients import RoleClient
from src.delegate import DelegateSubmission
from src.issue_expansion import Candidate, generate_candidates
from src.models import (
    IssueType,
    OutcomeValue,
    Party,
    Proposal,
    RatificationResponse,
    RejectionCategory,
    RejectionReason,
)
from src.nash import (
    DEFAULT_GRID_BUDGET,
    GridTooLarge,
    NashResult,
    SensitivityReport,
    enumerate_grid,
    nash_bargain,
    sensitivity_analysis,
)
from src.redaction import FirewallLeak, filter_rationale_text
from src.utility import IssueDefinition, UtilityFunction, ValueMap


MAX_PHASE2_ROUNDS = 2
MAX_RATIONALE_RETRIES = 3
MAX_REJECTIONS_PER_PARTY = 3
_RATIONALE_PROMPT_PATH = Path(__file__).parent.parent / "prompts" / "mediator_rationale.md"


InterestResolver = Callable[["Candidate"], dict[Party, dict]]
ResponseCollector = Callable[[Proposal, Party], RatificationResponse]
UtilityUpdater = Callable[[UtilityFunction, RejectionReason], UtilityFunction]
RationaleGenerator = Callable[["DecisionRecord"], "Rationale"]


class DecisionRecord(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    nash_result: NashResult | None
    sensitivity_report: SensitivityReport | None
    ir_size: int
    pareto_ir_size: int
    phase2_rounds_used: int = 0


class IssueRationale(BaseModel):
    model_config = ConfigDict(frozen=True)
    issue_name: str
    rationale: str


class Rationale(BaseModel):
    model_config = ConfigDict(frozen=True)
    settlement_summary: str
    why_this: str
    issue_rationales: list[IssueRationale]


class Phase3Outcome(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)
    status: str                          # "success" | "impasse" | "terminated"
    final_decision: DecisionRecord | None = None
    final_proposal: Proposal | None = None
    rejection_counts: dict[Party, int] = Field(default_factory=dict)
    impasse_reason: str | None = None    # "rejection_cap" | "ir_empty_phase2_exhausted"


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

    def generate_rationale(
        self,
        client: RoleClient,
        decision_record: DecisionRecord,
        private_numerics_pence: list[int],
        private_strings: list[str],
    ) -> Rationale:
        prompt = _RATIONALE_PROMPT_PATH.read_text(encoding="utf-8")
        summary = {
            "settlement": decision_record.nash_result.settlement if decision_record.nash_result else None,
            "ir_size": decision_record.ir_size,
            "pareto_ir_size": decision_record.pareto_ir_size,
        }
        numerics_neg = list(private_numerics_pence)
        strings_neg = list(private_strings)

        last_error: Exception | None = None
        for attempt in range(MAX_RATIONALE_RETRIES):
            filled = (
                prompt
                .replace("{{decision_summary_json}}", json.dumps(summary))
                .replace("{{negation_numerics}}", json.dumps([n / 100 for n in numerics_neg]))
                .replace("{{negation_strings}}", json.dumps(strings_neg))
            )
            response = client.anthropic.messages.create(
                model="claude-sonnet-4-6",
                max_tokens=2048,
                system=client.system_prompt_base,
                messages=[{"role": "user", "content": filled}],
            )
            text = response.content[0].text
            try:
                data = extract_json(text)
                rationale = Rationale(**data)
            except Exception as e:
                last_error = e
                continue
            # Scan every free-text field through the filter.
            try:
                filter_rationale_text(
                    rationale.settlement_summary + " " + rationale.why_this + " " +
                    " ".join(ir.rationale for ir in rationale.issue_rationales),
                    private_numerics_pence=numerics_neg,
                    private_strings=strings_neg,
                )
                return rationale
            except FirewallLeak as e:
                last_error = e
                # Addendum D4 L3: each retry augments the negation list with
                # the specific offending substring(s) from the prior attempt.
                if e.numeric_pence is not None and e.numeric_pence not in numerics_neg:
                    numerics_neg.append(e.numeric_pence)
                if e.string is not None and e.string not in strings_neg:
                    strings_neg.append(e.string)
                continue
        raise last_error if last_error else RuntimeError("Rationale failed for unknown reason")

    def run_phase_3(
        self,
        response_collector: ResponseCollector,
        utility_updater: UtilityUpdater,
        rationale_generator: RationaleGenerator,
        revalidation_hook: Callable[[Party], "UtilityFunction | None"] | None = None,
    ) -> Phase3Outcome:
        """Loop: run Phase 1 → propose → collect both → process → repeat.

        Terminates on both-accept (success), party-terminate (terminated),
        or per-party rejection cap (impasse). IR-empty handling delegated
        to the caller via Phase 2 trigger (session-level orchestration).
        """
        rejection_counts: dict[Party, int] = {Party.A: 0, Party.B: 0}

        while True:
            record = self.run_phase_1()
            if record.nash_result is None:
                return Phase3Outcome(
                    status="impasse",
                    final_decision=record,
                    rejection_counts=rejection_counts,
                    impasse_reason="ir_empty_phase2_exhausted",
                )

            # Sensitivity-flagged revalidation (SPEC §7.4).
            if (
                revalidation_hook is not None
                and record.sensitivity_report is not None
                and not record.sensitivity_report.stable
            ):
                flipped_under = record.sensitivity_report.flipped_under
                revised = False
                if any("u_a" in name for name in flipped_under):
                    updated = revalidation_hook(Party.A)
                    if updated is not None:
                        self._u_a = updated
                        revised = True
                if any("u_b" in name for name in flipped_under):
                    updated = revalidation_hook(Party.B)
                    if updated is not None:
                        self._u_b = updated
                        revised = True
                if revised:
                    continue

            rationale = rationale_generator(record)
            proposal = Proposal(settlement=record.nash_result.settlement, rationale=rationale.model_dump())

            # Deterministic synchronous barrier: collect BOTH before applying updates.
            response_a = response_collector(proposal, Party.A)
            response_b = response_collector(proposal, Party.B)

            if response_a.verdict == "terminate" or response_b.verdict == "terminate":
                return Phase3Outcome(
                    status="terminated",
                    final_decision=record,
                    final_proposal=proposal,
                    rejection_counts=rejection_counts,
                )

            if response_a.verdict == "accept" and response_b.verdict == "accept":
                return Phase3Outcome(
                    status="success",
                    final_decision=record,
                    final_proposal=proposal,
                    rejection_counts=rejection_counts,
                )

            if response_a.verdict == "reject":
                rejection_counts[Party.A] += 1
                assert response_a.rejection_reason is not None and self._u_a is not None
                self._u_a = utility_updater(self._u_a, response_a.rejection_reason)
            if response_b.verdict == "reject":
                rejection_counts[Party.B] += 1
                assert response_b.rejection_reason is not None and self._u_b is not None
                self._u_b = utility_updater(self._u_b, response_b.rejection_reason)

            if (
                rejection_counts[Party.A] >= MAX_REJECTIONS_PER_PARTY
                or rejection_counts[Party.B] >= MAX_REJECTIONS_PER_PARTY
            ):
                return Phase3Outcome(
                    status="impasse",
                    final_decision=record,
                    final_proposal=proposal,
                    rejection_counts=rejection_counts,
                    impasse_reason="rejection_cap",
                )
