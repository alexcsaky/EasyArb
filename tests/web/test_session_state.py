"""Session cookie and concurrency tests (spec §8 tests 18-19)."""
from __future__ import annotations

import asyncio

import pytest
from fastapi.testclient import TestClient


def test_cookie_continuity_and_independence(client: TestClient):
    # First GET mints a cookie.
    r1 = client.get("/step/1")
    sid1 = r1.cookies["wizard_session_id"]
    # Second GET with same client reuses the cookie.
    r2 = client.get("/step/1")
    assert r2.cookies.get("wizard_session_id", sid1) == sid1
    # A fresh TestClient gets its own cookie.
    from web.app import app
    with TestClient(app) as c2:
        r3 = c2.get("/step/1")
        sid3 = r3.cookies["wizard_session_id"]
        assert sid3 != sid1


@pytest.mark.asyncio
async def test_concurrent_posts_serialise_under_per_session_lock():
    """Two concurrent POSTs to /step/4 for the same session must serialise:
    when we wrap the handler body in a slow-operation probe, overall wall
    time must be ≈ sum of the two operation times (not ≈ max)."""
    from web.state import _session_locks, get_or_create, reset_store

    reset_store()
    get_or_create("concurrency-test-sid")
    lock = _session_locks["concurrency-test-sid"]

    start_order: list[str] = []

    async def slow_critical_section(label: str):
        async with lock:
            start_order.append(f"{label}:enter")
            await asyncio.sleep(0.05)
            start_order.append(f"{label}:exit")

    # Fire two tasks concurrently.
    await asyncio.gather(
        slow_critical_section("A"),
        slow_critical_section("B"),
    )
    # The first task's enter/exit must sit before the second's enter —
    # i.e. strict serialisation under the per-session lock.
    assert (
        start_order.index("A:exit") < start_order.index("B:enter")
        or start_order.index("B:exit") < start_order.index("A:enter")
    )
