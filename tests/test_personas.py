import pytest
from pydantic import ValidationError

from src.personas import (
    BATNADrivers,
    LatentInterest,
    PersonaDefinition,
    StatedInterest,
)


def test_persona_definition_minimal_construction(pence):
    p = PersonaDefinition(
        party_name="Alpha Consulting",
        company_name="Alpha Consulting Ltd",
        background="We completed a project for Party B; they paid £6000 of £18000 invoiced.",
        stated_interests=[
            StatedInterest(
                issue_name="payment_amount",
                preferred_outcome="12000",
                worth_in_pence=pence(12000),
            )
        ],
        latent_interests=[
            LatentInterest(
                issue_name="continued_retainer",
                description="Would value resuming the monthly retainer.",
                worth_in_pence=pence(3000),
                reveal_if_probed=True,
            )
        ],
        batna_drivers=BATNADrivers(
            escalation_option="small_claims",
            cost_estimate_pence=pence(2000),
            duration_months=6,
            p_success=0.7,
            p_collection=0.9,
        ),
        communication_style="Direct and numeric; mentions cash flow often.",
    )
    assert p.party_name == "Alpha Consulting"
    assert len(p.latent_interests) == 1


def test_persona_rejects_empty_background():
    with pytest.raises(ValidationError):
        PersonaDefinition(
            party_name="X",
            company_name=None,
            background="",
            stated_interests=[],
            latent_interests=[],
            batna_drivers=BATNADrivers(
                escalation_option="none",
                cost_estimate_pence=0,
                duration_months=0,
                p_success=0.0,
                p_collection=0.0,
            ),
            communication_style="curt",
        )
