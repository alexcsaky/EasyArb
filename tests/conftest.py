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
