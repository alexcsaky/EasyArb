"""Shared pytest fixtures for EasyArb tests."""
from __future__ import annotations

from decimal import Decimal

import pytest


@pytest.fixture
def pence():
    """Convenience: turn £X into integer pence."""
    def _convert(pounds: float | int | str | Decimal) -> int:
        return int(Decimal(str(pounds)) * 100)
    return _convert


@pytest.fixture(autouse=True)
def _reset_role_clients():
    """Clear the module-level RoleClient cache between tests to avoid env-var bleed."""
    try:
        from src.clients import _RoleClients
        _RoleClients.reset_cache()
    except ImportError:
        pass
    yield
