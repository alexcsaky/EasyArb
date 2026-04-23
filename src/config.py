"""Shared runtime configuration helpers.

Keep this module free of cross-src imports so it can be loaded at the very
top of an entrypoint (main.py, web/app.py) before anything else runs.
"""
from __future__ import annotations

from pathlib import Path


def load_env() -> None:
    """Auto-load a .env file from the current working directory, if present.

    Silent no-op if python-dotenv is not installed or no .env file exists.
    Safe to call multiple times; python-dotenv handles idempotency.
    """
    try:
        from dotenv import load_dotenv
    except ImportError:
        return

    # Look for .env in the current working directory
    env_file = Path.cwd() / ".env"
    if env_file.is_file():
        load_dotenv(env_file, override=True)
