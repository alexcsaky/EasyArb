"""Internal helpers for parsing LLM text responses.

The Anthropic API's default behaviour on current-gen models often wraps JSON
in markdown code fences or adds prose preamble/epilogue. These helpers make
the retry loops robust to those cases without relying on strict prompt
adherence (which temperature variance can still violate).
"""
from __future__ import annotations

import json
import re
from typing import Any


# Matches a ```[json] ... ``` fenced block. Non-greedy so it grabs the first one.
_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL)


def extract_json(text: str) -> Any:
    """Parse JSON from `text`, tolerating code fences and surrounding prose.

    Strategy (in order):
      1. Try to parse the whole string as JSON (fast path).
      2. If the string contains a ```...``` code fence, parse its contents.
      3. Otherwise, find the first `{` and last `}` and parse that slice.

    Raises `json.JSONDecodeError` if no parse succeeds; the message includes
    a truncated snippet of the offending input so callers can diagnose.
    """
    stripped = text.strip()
    try:
        return json.loads(stripped)
    except json.JSONDecodeError:
        pass

    fence = _FENCE_RE.search(stripped)
    if fence:
        inner = fence.group(1).strip()
        try:
            return json.loads(inner)
        except json.JSONDecodeError:
            pass

    first = stripped.find("{")
    last = stripped.rfind("}")
    if first != -1 and last != -1 and last > first:
        candidate = stripped[first : last + 1]
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            pass

    # Out of strategies — raise with a diagnostic snippet.
    snippet = stripped[:200] + ("..." if len(stripped) > 200 else "")
    raise json.JSONDecodeError(
        f"Could not extract JSON from LLM response (first 200 chars): {snippet!r}",
        stripped,
        0,
    )
