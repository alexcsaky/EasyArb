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

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from src.firewall import PrivateState
from src.models import Party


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
