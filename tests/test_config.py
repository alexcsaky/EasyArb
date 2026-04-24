"""Unit tests for src.config."""
from __future__ import annotations

import os

from src.config import load_env


def test_load_env_is_idempotent_and_silent(monkeypatch, tmp_path):
    """Calling load_env() should succeed whether or not a .env exists."""
    monkeypatch.chdir(tmp_path)       # no .env here
    load_env()                        # must not raise
    load_env()                        # calling twice is fine


def test_load_env_picks_up_an_env_file(monkeypatch, tmp_path):
    """If a .env is present, its keys land in os.environ."""
    env_path = tmp_path / ".env"
    env_path.write_text("EASYARB_TEST_LOAD_ENV=hello\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("EASYARB_TEST_LOAD_ENV", raising=False)

    load_env()

    assert os.environ.get("EASYARB_TEST_LOAD_ENV") == "hello"
