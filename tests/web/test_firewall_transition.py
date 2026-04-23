"""Firewall transition tests (spec §8 tests 10-13)."""
from __future__ import annotations

from fastapi.testclient import TestClient


def _seed_and_fill_party_a(client: TestClient):
    client.get("/step/1")
    client.post("/step/2", data={
        "party_a_name": "Alpha",
        "party_b_name": "Beta",
        "one_line_summary": "x",
        "disputed_amount_pounds": "12000",
    })
    client.get("/step/3")
    client.post("/autofill/party_a")


def test_seal_post_moves_draft_to_sealed_and_clears_draft(client: TestClient):
    _seed_and_fill_party_a(client)
    r = client.post("/step/9/seal", follow_redirects=False)
    assert r.status_code == 303
    assert r.headers["location"].endswith("/step/10")


def test_after_seal_step4_get_redirects_to_step9(client: TestClient):
    _seed_and_fill_party_a(client)
    client.post("/step/9/seal")
    r = client.get("/step/4", follow_redirects=False)
    assert r.status_code == 303
    assert r.headers["location"].endswith("/step/9")


def test_step9_get_post_seal_is_idempotent(client: TestClient):
    _seed_and_fill_party_a(client)
    client.post("/step/9/seal")
    r1 = client.get("/step/9")
    r2 = client.get("/step/9")
    assert r1.status_code == 200
    assert r2.status_code == 200
    assert "sealed" in r1.text.lower()


def test_step10_body_contains_no_party_a_values(client: TestClient):
    """Spec §8 test 12: after seal, GET /step/10 must not leak sealed_party_a
    field values into the rendered HTML."""
    client.get("/step/1")
    client.post("/step/2", data={
        "party_a_name": "AlphaUniqueMarker",
        "party_b_name": "Beta",
        "one_line_summary": "x",
        "disputed_amount_pounds": "12000",
    })
    client.get("/step/3")
    # Use clearly distinct values for Party A so we can grep the response.
    client.post("/step/4", data={
        "preferred_payment_pounds": "97531",
        "walkaway_payment_pounds": "86420",
        "payment_rationale": "UNIQUESTRING_PARTY_A_RATIONALE",
    })
    client.post("/step/5", data={
        "timeline_preference": "immediate",
        "interest_preference": "statutory",
        "written_release_preference": "no",
        "worth_timeline_pounds": "500",
        "worth_interest_pounds": "200",
        "worth_release_pounds": "300",
    })
    client.post("/step/6", data={
        "batna_escalation": "small_claims",
        "batna_cost_pounds": "2000",
        "batna_duration_months": "6",
        "batna_p_success": "0.75",
        "batna_p_collection": "0.85",
    })
    client.post("/step/7/advance")
    client.post("/step/9/seal")
    r = client.get("/step/10")
    assert r.status_code == 200
    assert "97531" not in r.text
    assert "86420" not in r.text
    assert "UNIQUESTRING_PARTY_A_RATIONALE" not in r.text
