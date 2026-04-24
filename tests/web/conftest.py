"""Shared fixtures for tests/web/.

Provides a FastAPI TestClient and resets the in-memory session store
between every test so cookies/state don't leak."""
from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from web.app import app
from web.state import reset_store


@pytest.fixture
def client() -> Iterator[TestClient]:
    reset_store()
    with TestClient(app) as c:
        yield c
    reset_store()
