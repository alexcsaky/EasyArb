"""Delegate class: holds per-party private state, exposes a narrow mediator interface.

Per addendum D4 Layer 1, *all* sensitive per-party fields live inside
owner-tagged `PrivateState` containers. The class exposes only a
`DelegateSubmission` view to the mediator. The `PrivateState` wrapping is
load-bearing — `assert_no_cross_access` in tests detects leaks by walking
object graphs for PrivateState instances with the wrong owner. Raw
`dict`/`int` private fields would silently escape that check.

This module does NOT make LLM calls directly; those live in the Task 16/17
elicitation helpers. The Delegate composes those results into PrivateState.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, ValidationError

from src._parse import extract_json
from src.clients import RoleClient
from src.firewall import PrivateState
from src.models import (
    IssueType,
    OutcomeValue,
    Party,
    Proposal,
    RatificationResponse,
    RejectionCategory,
    RejectionReason,
)
from src.utility import IssueDefinition, UtilityFunction, ValueMap


MAX_ELICITATION_RETRIES = 3

_ELICIT_PROMPT_PATH = Path(__file__).parent.parent / "prompts" / "delegate_elicit.md"


SubmissionStatus = Literal["not_started", "in_progress", "submitted"]


class DelegateSubmission(BaseModel):
    """The view the mediator receives. No raw principal conversation."""
    model_config = ConfigDict(frozen=True)

    party: Party
    utility_json: dict[str, Any]       # structured UtilityFunction dump
    batna_pence: int


class Delegate:
    def __init__(self, party: Party):
        self.party: Party = party
        self.submission_status: SubmissionStatus = "not_started"
        # All sensitive fields wrapped in owner-tagged PrivateState so
        # assert_no_cross_access catches any cross-delegate leak.
        self._private_state: PrivateState = PrivateState(
            owner=party.value,
            payload={
                "utility_json": None,       # dict | None
                "batna_pence": None,        # int | None
                "transcript": [],           # list[dict]
            },
        )

    # Owner-scoped getters/setters — writing non-owner fields raises.
    def set_utility_json(self, utility_json: dict[str, Any]) -> None:
        self._private_state.payload["utility_json"] = utility_json

    def set_batna_pence(self, batna_pence: int) -> None:
        self._private_state.payload["batna_pence"] = batna_pence

    def _get_private(self) -> dict[str, Any]:
        return self._private_state.read_as(self.party.value)

    def start(self) -> None:
        self.submission_status = "in_progress"

    def mark_submitted(self) -> None:
        priv = self._get_private()
        if priv["utility_json"] is None:
            raise RuntimeError("Cannot submit: utility not elicited")
        if priv["batna_pence"] is None:
            raise RuntimeError("Cannot submit: batna not elicited")
        self.submission_status = "submitted"

    def as_submission(self) -> DelegateSubmission | None:
        if self.submission_status != "submitted":
            return None
        priv = self._get_private()
        return DelegateSubmission(
            party=self.party,
            utility_json=priv["utility_json"],
            batna_pence=priv["batna_pence"],
        )

    def present_proposal(
        self,
        proposal: Proposal,
        principal: "Principal",
    ) -> RatificationResponse:
        """Show the proposal to the principal and parse their verdict.

        The principal returns "accept" | "reject" | "terminate". On reject, a
        follow-up `QuestionIntent.REJECT_REASON` elicits a structured reason.
        """
        # Local import to avoid circular (principal imports personas which has
        # no issue here; but keeping models as the type source prevents cycles).
        from src.principal import Principal as _Principal, QuestionIntent
        verdict_raw = principal.respond(
            question=f"Proposal: {proposal.settlement}. Accept, reject, or terminate?",
            intent=QuestionIntent.RATIFY_PROPOSAL,
        ).strip().lower()

        if verdict_raw.startswith("accept"):
            return RatificationResponse(verdict="accept")
        if verdict_raw.startswith("terminate"):
            return RatificationResponse(verdict="terminate")

        # Reject path.
        reason_raw = principal.respond(
            question="Please state the reason for rejection.",
            intent=QuestionIntent.REJECT_REASON,
        )
        category = self._parse_rejection_category(reason_raw)
        return RatificationResponse(
            verdict="reject",
            rejection_reason=RejectionReason(
                category=category,
                free_text=reason_raw,
            ),
        )

    @staticmethod
    def _parse_rejection_category(text: str) -> RejectionCategory:
        """Pick a category by searching for category keywords in the free text."""
        lower = text.lower()
        for cat in RejectionCategory:
            key = cat.value.replace("_", " ")
            if cat.value in lower or key in lower:
                return cat
        return RejectionCategory.OTHER


# ---------------------------------------------------------------------------
# LLM-driven preference elicitation
# ---------------------------------------------------------------------------


def _load_prompt(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def elicit_preferences(
    client: RoleClient,
    issues_spec: list[dict],
    transcript: list[dict],
) -> UtilityFunction:
    """Drive LLM preference elicitation; return a validated UtilityFunction.

    Retries up to MAX_ELICITATION_RETRIES on schema violations. Each retry
    appends the assistant's prior reply + a corrective user message so the
    message list strictly alternates user/assistant (required by Anthropic API).
    """
    prompt = _load_prompt(_ELICIT_PROMPT_PATH)
    filled = prompt.replace("{{issues_json}}", json.dumps(issues_spec)) \
                   .replace("{{conversation_so_far}}", json.dumps(transcript))
    messages: list[dict] = [{"role": "user", "content": filled}]
    last_error: Exception | None = None
    for attempt in range(MAX_ELICITATION_RETRIES):
        response = client.anthropic.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=4096,
            system=client.system_prompt_base,
            messages=messages,
        )
        text = response.content[0].text
        messages.append({"role": "assistant", "content": text})
        try:
            data = extract_json(text)
        except json.JSONDecodeError as e:
            last_error = ValueError(f"invalid JSON: {e}")
            messages.append({"role": "user", "content": "Return only a valid JSON object, no prose, no code fences."})
            continue
        try:
            return _utility_from_raw(data)
        except (ValidationError, KeyError, ValueError) as e:
            last_error = e
            messages.append({
                "role": "user",
                "content": f"Schema error: {e}. Correct and return only the JSON."
            })
    raise ValueError(f"Did not produce a valid UtilityFunction after {MAX_ELICITATION_RETRIES} attempts: {last_error}")


def _utility_from_raw(data: dict) -> UtilityFunction:
    """Build a UtilityFunction from raw LLM JSON (validates types)."""
    issues_raw = data.get("issues")
    if not isinstance(issues_raw, list):
        raise ValueError("'issues' must be a list")
    issues: list[IssueDefinition] = []
    for raw in issues_raw:
        domain = [OutcomeValue.from_raw(v) for v in raw["domain"]]
        vm = ValueMap(entries=raw["value_map"])
        issues.append(
            IssueDefinition(
                name=raw["name"],
                type=IssueType(raw["type"]),
                domain=domain,
                value_map=vm,
                reservation_value_pence=int(raw["reservation_value_pence"]),
            )
        )
    return UtilityFunction(issues=issues)
