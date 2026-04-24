"""Party A elicitation screens (spec §8 tests 8-9)."""
from __future__ import annotations

from fastapi.testclient import TestClient


def _seed_context(client: TestClient):
    client.get("/step/1")
    client.post("/step/2", data={
        "party_a_name": "Alpha",
        "party_b_name": "Beta",
        "one_line_summary": "Fee dispute",
        "disputed_amount_pounds": "12000",
    })


def test_step4_post_persists_payment_and_refresh_prefills(client: TestClient):
    _seed_context(client)
    client.post("/step/4", data={
        "preferred_payment_pounds": "12000",
        "walkaway_payment_pounds": "8500",
        "payment_rationale": "We want it in full.",
    })
    r = client.get("/step/5")
    assert r.status_code == 200
    # Step 4 refreshed via GET should show the prefilled values.
    r4 = client.get("/step/4")
    assert "12000" in r4.text
    assert "8500" in r4.text


def test_step6_post_rejects_probability_out_of_range(client: TestClient):
    _seed_context(client)
    # Advance minimally through steps 4 and 5.
    client.post("/step/4", data={
        "preferred_payment_pounds": "12000",
        "walkaway_payment_pounds": "8500",
        "payment_rationale": "x",
    })
    client.post("/step/5", data={
        "timeline_preference": "immediate",
        "interest_preference": "statutory",
        "written_release_preference": "no",
        "worth_timeline_pounds": "500",
        "worth_interest_pounds": "200",
        "worth_release_pounds": "300",
    })
    # p_success > 1.0 must 400.
    r = client.post("/step/6", data={
        "batna_escalation": "small_claims",
        "batna_cost_pounds": "2000",
        "batna_duration_months": "6",
        "batna_p_success": "1.5",
        "batna_p_collection": "0.85",
    })
    assert r.status_code == 400
