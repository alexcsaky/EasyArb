"""Privacy-tagged structured logging (addendum D8).

Every log entry is a plain dict with a `_privacy` subdict mapping field
names to `PrivacyTag` values. The logger appends JSON lines to a target
file handle; at session-end `redact_log_entry` transforms the stream.
"""
from __future__ import annotations

import json
from enum import Enum
from pathlib import Path
from typing import IO, Any


class PrivacyTag(str, Enum):
    PUBLIC = "public"
    SHAREABLE_VIA_MEDIATOR = "shareable_via_mediator"
    PRIVATE_A = "private_a"
    PRIVATE_B = "private_b"
    PRIVATE_BOTH = "private_both"
    FIREWALL_VIOLATION = "firewall_violation"


def make_event(
    event_type: str,
    payload: dict[str, Any],
    privacy_map: dict[str, PrivacyTag],
) -> dict[str, Any]:
    """Build a log entry with co-located privacy tags."""
    entry = {"event": event_type, **payload}
    entry["_privacy"] = {k: v.value for k, v in privacy_map.items()}
    return entry


def write_event(target: IO[str], entry: dict[str, Any]) -> None:
    target.write(json.dumps(entry) + "\n")


def append_event_to_file(path: Path, entry: dict[str, Any]) -> None:
    with path.open("a", encoding="utf-8") as f:
        write_event(f, entry)
