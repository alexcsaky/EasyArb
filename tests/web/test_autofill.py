"""Autofill endpoint tests (spec §8 tests 6-7)."""
from __future__ import annotations

from fastapi.testclient import TestClient


def _seed_context(client: TestClient):
    client.get("/step/1")
    client.post("/step/2", data={
        "party_a_name": "Alpha",
        "party_b_name": "Beta",
        "one_line_summary": "x",
        "disputed_amount_pounds": "12000",
    })


def test_autofill_party_a_populates_and_redirects(client: TestClient):
    _seed_context(client)
    client.get("/step/3")  # ensures active_role = party_a
    r = client.post("/autofill/party_a", follow_redirects=False)
    assert r.status_code == 303
    assert r.headers["location"].endswith("/step/4")
    # Visit step 4 and confirm prefilled.
    r4 = client.get("/step/4")
    # Walk-away should be populated (8500 from canonical persona).
    assert "8500" in r4.text


def test_autofill_party_b_only_after_seal(client: TestClient):
    _seed_context(client)
    client.get("/step/3")
    # Before seal, autofill_party_b must NOT populate party_b and must
    # redirect without landing on /step/11.
    r_pre = client.post("/autofill/party_b", follow_redirects=False)
    assert r_pre.status_code == 303
    assert not r_pre.headers["location"].endswith("/step/11")
    # After seal, autofill_party_b works.
    client.post("/autofill/party_a")
    client.post("/step/9/seal")
    r_post = client.post("/autofill/party_b", follow_redirects=False)
    assert r_post.status_code == 303
    assert r_post.headers["location"].endswith("/step/11")
    r11 = client.get("/step/11")
    # Canonical party B preferred payment is 6000.
    assert "6000" in r11.text
