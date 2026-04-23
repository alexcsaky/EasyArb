import json
from unittest.mock import MagicMock

import pytest

from src.clients import Role, RoleClient
from src.issue_expansion import (
    Candidate,
    CandidateDomainTooLarge,
    generate_candidates,
)


def _fake_mediator_client(reply_text: str) -> RoleClient:
    fake = MagicMock()
    fake.messages.create.return_value = MagicMock(content=[MagicMock(text=reply_text)])
    return RoleClient(role=Role.MEDIATOR, anthropic=fake, system_prompt_base="x")


def test_generate_candidates_returns_structured_list():
    reply = json.dumps({
        "candidates": [
            {
                "issue_name": "continued_retainer",
                "neutral_description": "Whether to resume the monthly retainer.",
                "grounding": "A",
                "proposed_domain": ["resume", "modified", "terminate"],
            },
            {
                "issue_name": "mutual_non_disparagement",
                "neutral_description": "Mutual commitment not to disparage publicly.",
                "grounding": "B",
                "proposed_domain": ["yes", "no"],
            },
        ]
    })
    client = _fake_mediator_client(reply)
    candidates = generate_candidates(
        client=client,
        party_a_summary={"latent_interests": [{"issue_name": "continued_retainer"}]},
        party_b_summary={"latent_interests": [{"issue_name": "mutual_non_disparagement"}]},
    )
    assert len(candidates) == 2
    assert isinstance(candidates[0], Candidate)
    assert candidates[0].issue_name == "continued_retainer"
    assert candidates[1].grounding == "B"


def test_generate_candidates_rejects_domain_over_four_values():
    reply = json.dumps({
        "candidates": [
            {
                "issue_name": "schedule",
                "neutral_description": "Payment schedule.",
                "grounding": "both",
                "proposed_domain": ["lump", "2x", "3x", "4x", "5x"],   # 5 → too many
            }
        ]
    })
    client = _fake_mediator_client(reply)
    with pytest.raises(CandidateDomainTooLarge):
        generate_candidates(
            client=client,
            party_a_summary={},
            party_b_summary={},
        )


def test_generate_candidates_caps_at_five():
    candidates = [
        {
            "issue_name": f"cand_{i}",
            "neutral_description": "desc",
            "grounding": "both",
            "proposed_domain": ["a", "b"],
        }
        for i in range(7)
    ]
    reply = json.dumps({"candidates": candidates})
    client = _fake_mediator_client(reply)
    result = generate_candidates(
        client=client,
        party_a_summary={},
        party_b_summary={},
    )
    assert len(result) == 5
