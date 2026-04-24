"""Dispute context screen routes (spec §8 tests 3-5)."""
from __future__ import annotations

from fastapi.testclient import TestClient


def _valid_form() -> dict:
    return {
        "party_a_name": "Alpha Co",
        "party_b_name": "Beta Co",
        "one_line_summary": "Service fee dispute.",
        "disputed_amount_pounds": "12000",
    }


def test_post_step2_valid_redirects_to_step3(client: TestClient):
    client.get("/step/1")  # mint cookie
    r = client.post("/step/2", data=_valid_form(), follow_redirects=False)
    assert r.status_code == 303
    assert r.headers["location"].endswith("/step/3")


def test_post_step2_zero_amount_returns_400(client: TestClient):
    client.get("/step/1")
    bad = _valid_form() | {"disputed_amount_pounds": "0"}
    r = client.post("/step/2", data=bad)
    assert r.status_code == 400
    assert "disputed amount" in r.text.lower()


def test_post_step2_preserves_values_on_revisit(client: TestClient):
    client.get("/step/1")
    client.post("/step/2", data=_valid_form())
    r = client.get("/step/2")
    assert r.status_code == 200
    assert "Alpha Co" in r.text
    assert "12000" in r.text
