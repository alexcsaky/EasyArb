"""Principal implementations: PersonaBackend (LLM) and ScriptedBackend (canned).

Addendum D1: delegates talk to a `Principal`, which dispatches to whichever
backend is configured. Scripted mode is used in CI and for screen-recorded
demos; persona mode drives the narrative demo where the delegate has to
genuinely extract information.
"""
from __future__ import annotations

from enum import Enum
from pathlib import Path
from typing import Protocol

from pydantic import BaseModel, ConfigDict

from src.clients import RoleClient
from src.personas import PersonaDefinition


_PERSONA_PROMPT_PATH = Path(__file__).parent.parent / "prompts" / "persona_respond.md"


class QuestionIntent(str, Enum):
    ASK_DISPUTE_FACTS = "ask_dispute_facts"
    ASK_PREFERRED_PAYMENT = "ask_preferred_payment"
    ASK_WALKAWAY_PAYMENT = "ask_walkaway_payment"
    ASK_WTP_FOR_ISSUE = "ask_wtp_for_issue"
    ASK_BATNA_PARAMS = "ask_batna_params"
    VALIDATE_SCENARIO = "validate_scenario"
    PHASE2_INTEREST_CHECK = "phase2_interest_check"
    RATIFY_PROPOSAL = "ratify_proposal"
    REJECT_REASON = "reject_reason"
    RE_VERIFY_WEIGHTS = "re_verify_weights"   # SPEC §7.4 sensitivity re-validation


class ScriptedReplies(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)
    entries: dict[QuestionIntent, str]
    fallback: str


class PrincipalBackend(Protocol):
    def respond(self, question: str, intent: QuestionIntent) -> str: ...


class ScriptedBackend:
    """Returns canned replies keyed by QuestionIntent; fallback for anything else."""
    def __init__(self, replies: ScriptedReplies):
        self._replies = replies

    def respond(self, question: str, intent: QuestionIntent) -> str:
        return self._replies.entries.get(intent, self._replies.fallback)


class Principal:
    """Thin dispatch wrapper around a backend."""
    def __init__(self, backend: PrincipalBackend):
        self._backend = backend

    def respond(self, question: str, intent: QuestionIntent) -> str:
        return self._backend.respond(question, intent)


class PersonaBackend:
    """LLM-driven principal responding as a persona."""
    def __init__(self, client: RoleClient, persona: PersonaDefinition):
        self._client = client
        self._persona = persona
        self._prompt_template = _PERSONA_PROMPT_PATH.read_text(encoding="utf-8")

    def respond(self, question: str, intent: QuestionIntent) -> str:
        filled = (
            self._prompt_template
            .replace("{{persona_json}}", self._persona.model_dump_json())
            .replace("{{intent}}", intent.value)
            .replace("{{question}}", question)
        )
        response = self._client.anthropic.messages.create(
            model="claude-opus-4-7",
            max_tokens=1024,
            system=self._client.system_prompt_base,
            messages=[{"role": "user", "content": filled}],
            temperature=0.2,
        )
        return response.content[0].text
