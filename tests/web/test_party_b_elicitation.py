"""Party B elicitation (spec §8 tests 14-15)."""
from __future__ import annotations

from fastapi.testclient import TestClient


def _seed_and_seal_party_a(client: TestClient):
    client.get("/step/1")
    client.post("/step/2", data={
        "party_a_name": "Alpha", "party_b_name": "Beta",
        "one_line_summary": "x", "disputed_amount_pounds": "12000",
    })
    client.get("/step/3")
    client.post("/autofill/party_a")
    client.post("/step/9/seal")


def test_party_b_screens_mirror_party_a_behaviour(client: TestClient):
    _seed_and_seal_party_a(client)
    # Step 11 persists payment + other issues.
    r11 = client.post("/step/11", data={
        "preferred_payment_pounds": "6000",
        "walkaway_payment_pounds": "9000",
        "payment_rationale": "We think 6k is fair.",
        "timeline_preference": "90d",
        "interest_preference": "none",
        "written_release_preference": "yes",
        "worth_timeline_pounds": "300",
        "worth_interest_pounds": "300",
        "worth_release_pounds": "800",
    }, follow_redirects=False)
    assert r11.status_code == 303
    # Step 12 persists BATNA.
    r12 = client.post("/step/12", data={
        "batna_escalation": "defend_small_claims",
        "batna_cost_pounds": "2500",
        "batna_duration_months": "7",
        "batna_p_success": "0.4",
        "batna_p_collection": "1.0",
    }, follow_redirects=False)
    assert r12.status_code == 303


def test_step13_confirm_incomplete_inputs_returns_400(client: TestClient):
    """Spec §8 test 15: POST /step/13/confirm with incomplete Party B draft
    returns 400 rather than silently invoking the mediator."""
    _seed_and_seal_party_a(client)
    # party_b_draft is empty (no step 11 / 12 POSTs) — _party_b_complete fails.
    r = client.post("/step/13/confirm", follow_redirects=False)
    assert r.status_code == 400
