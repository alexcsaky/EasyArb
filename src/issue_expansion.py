"""Phase 2 issue expansion (addendum D6, SPEC §3.4).

The mediator generates candidate issues not raised by either party but
plausibly valued by both. Per addendum §6: each candidate's domain is
capped at 4 discrete values; candidates exceeding this raise
CandidateDomainTooLarge. At most 5 candidates per round are accepted.
"""
from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from src._parse import extract_json
from src.clients import RoleClient


MAX_CANDIDATES_PER_ROUND = 5
MAX_DOMAIN_VALUES = 4
_EXPAND_PROMPT_PATH = Path(__file__).parent.parent / "prompts" / "mediator_expand.md"


class CandidateDomainTooLarge(Exception):
    """A Phase 2 candidate proposed more than MAX_DOMAIN_VALUES outcomes."""


class Candidate(BaseModel):
    model_config = ConfigDict(frozen=True)

    issue_name: str = Field(min_length=1)
    neutral_description: str = Field(min_length=1)
    grounding: str  # "A" | "B" | "both"
    proposed_domain: list[str] = Field(min_length=2)

    @field_validator("proposed_domain")
    @classmethod
    def _max_four_values(cls, v: list[str]) -> list[str]:
        if len(v) > MAX_DOMAIN_VALUES:
            raise ValueError(
                f"proposed_domain has {len(v)} values; max {MAX_DOMAIN_VALUES}"
            )
        return v

    @field_validator("grounding")
    @classmethod
    def _valid_grounding(cls, v: str) -> str:
        if v not in ("A", "B", "both"):
            raise ValueError(f"grounding must be 'A', 'B', or 'both'; got {v!r}")
        return v


def generate_candidates(
    client: RoleClient,
    party_a_summary: dict,
    party_b_summary: dict,
) -> list[Candidate]:
    """Call the mediator LLM once and parse candidates.

    Returns at most MAX_CANDIDATES_PER_ROUND candidates. Raises
    CandidateDomainTooLarge if any candidate's domain exceeds the cap.
    """
    prompt = _EXPAND_PROMPT_PATH.read_text(encoding="utf-8")
    filled = (
        prompt.replace("{{party_a_summary}}", json.dumps(party_a_summary))
              .replace("{{party_b_summary}}", json.dumps(party_b_summary))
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
    except json.JSONDecodeError as e:
        raise ValueError(f"Mediator expansion returned invalid JSON: {e}")
    raw = data.get("candidates", [])
    if not isinstance(raw, list):
        raise ValueError("Expansion output missing 'candidates' list")
    out: list[Candidate] = []
    for entry in raw:
        # Pre-validate domain size explicitly (more robust than string-matching
        # Pydantic error messages, which vary across versions).
        domain = entry.get("proposed_domain", [])
        if isinstance(domain, list) and len(domain) > MAX_DOMAIN_VALUES:
            raise CandidateDomainTooLarge(
                f"Candidate {entry.get('issue_name', '?')!r} proposed "
                f"{len(domain)} outcomes (max {MAX_DOMAIN_VALUES})"
            )
        out.append(Candidate(**entry))
        if len(out) >= MAX_CANDIDATES_PER_ROUND:
            break
    return out
