"""Welcome screen routes (spec §8 tests 1-2)."""
from __future__ import annotations

from fastapi.testclient import TestClient


def test_get_root_sets_cookie_and_returns_start(client: TestClient):
    r = client.get("/", follow_redirects=False)
    # Either 200 direct render or 303 redirect to /step/1. Both acceptable.
    if r.status_code == 303:
        assert r.headers["location"].endswith("/step/1")
        r = client.get("/step/1")
    assert r.status_code == 200
    assert "wizard_session_id" in r.cookies
    assert "Start" in r.text


def test_get_step1_is_idempotent_with_same_cookie(client: TestClient):
    r1 = client.get("/step/1")
    sid = r1.cookies["wizard_session_id"]
    r2 = client.get("/step/1")
    assert r2.status_code == 200
    assert r2.cookies.get("wizard_session_id", sid) == sid
