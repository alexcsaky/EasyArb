"""Mediation terminal flow (spec §8 tests 16-17)."""
from __future__ import annotations

from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient


def _canned_rationale():
    """Factory that returns a mock Anthropic client with a canned rationale reply."""
    m = MagicMock()
    m.messages.create.return_value = MagicMock(content=[MagicMock(text=(
        '{"settlement_summary": "Both parties agree.","why_this": "Mutual benefit.","issue_rationales": []}'
    ))])
    return m


def _seed_full_wizard(client: TestClient):
    client.get("/step/1")
    client.post("/step/2", data={
        "party_a_name": "Alpha", "party_b_name": "Beta",
        "one_line_summary": "Fee dispute", "disputed_amount_pounds": "12000",
    })
    client.get("/step/3")
    client.post("/autofill/party_a")
    client.post("/step/9/seal")
    client.post("/autofill/party_b")


def test_step13_confirm_returns_interstitial_with_htmx_poll(client: TestClient):
    _seed_full_wizard(client)
    with patch("web.routes.mediate._mediator_anthropic_factory", _canned_rationale):
        r = client.post("/step/13/confirm", follow_redirects=False)
    assert r.status_code == 200
    # Interstitial must contain htmx polling attributes targeting /mediate/status/{sid}.
    assert "hx-get" in r.text
    assert "/mediate/status/" in r.text


def test_step14_renders_settlement(client: TestClient):
    _seed_full_wizard(client)
    with patch("web.routes.mediate._mediator_anthropic_factory", _canned_rationale):
        client.post("/step/13/confirm")
        r = client.get("/step/14")
    assert r.status_code == 200
    assert "SETTLEMENT AGREEMENT" in r.text
    assert "Fee dispute" in r.text
