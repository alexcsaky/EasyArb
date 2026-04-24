"""Hard filter for mediator-to-delegate content (addendum D4 Layer 3) and
session-end log redaction (addendum D8).

Match semantics per addendum §4 D4 Layer 3:

    Numeric:
      - Exact match
      - Match after rounding to nearest £1, £100, or £1000
      - Within ±0.5% of the value

    String:
      - Case-insensitive, whitespace-normalised substring match
      - Only strings of length >= 4 are considered leak-worthy

Settlement terms are exempt: they are scanned by `filter_settlement_terms`
(which is a no-op for numeric coincidence; use for schema-aware checks only).
"""
from __future__ import annotations

import re
from typing import Iterable


STRING_MIN_LENGTH = 4


class FirewallLeak(Exception):
    """Raised by `filter_rationale_text` when private data is detected.

    Carries the offending numeric value (pence) and/or string so the mediator's
    retry loop can augment the negation list (addendum D4 Layer 3).
    """
    def __init__(self, message: str, *, numeric_pence: int | None = None, string: str | None = None):
        super().__init__(message)
        self.numeric_pence = numeric_pence
        self.string = string


def _normalise_whitespace(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


def _extract_numbers(text: str) -> list[int]:
    """Extract all integer-like numeric tokens from `text`, as pence.

    Heuristic: match digit runs (with optional decimal) and treat them as £ amounts.
    Convert to pence (×100) for comparison. We normalise first by stripping
    currency glyphs and thousands-separator commas, otherwise `"£8,500"` would
    split into `8` and `500` and miss leaks.
    """
    normalised = re.sub(r"[£$€,]", "", text)
    out: list[int] = []
    for match in re.finditer(r"(?<!\d)(\d+(?:\.\d{1,2})?)(?!\d)", normalised):
        raw = match.group(1)
        if "." in raw:
            whole, dec = raw.split(".")
            pence = int(whole) * 100 + int(dec.ljust(2, "0"))
        else:
            pence = int(raw) * 100
        out.append(pence)
    return out


def _numeric_leak(value_pence: int, private_numerics: Iterable[int]) -> bool:
    for private in private_numerics:
        if value_pence == private:
            return True
        for granularity in (100, 10_000, 100_000):   # £1, £100, £1000 in pence
            if round(value_pence / granularity) == round(private / granularity):
                return True
        # ±0.5% tolerance.
        if private != 0 and abs(value_pence - private) / abs(private) <= 0.005:
            return True
    return False


def filter_rationale_text(
    text: str,
    private_numerics_pence: Iterable[int] = (),
    private_strings: Iterable[str] = (),
) -> None:
    """Raise FirewallLeak if any private value appears in `text`.

    FirewallLeak carries the offending value so callers can augment their
    retry-negation list.
    """
    # String pass.
    norm_text = _normalise_whitespace(text)
    for private in private_strings:
        if len(private) < STRING_MIN_LENGTH:
            continue
        if _normalise_whitespace(private) in norm_text:
            raise FirewallLeak(
                f"String leak: private value {private!r} found in output",
                string=private,
            )

    # Numeric pass.
    privates = list(private_numerics_pence)
    if privates:
        for value in _extract_numbers(text):
            if _numeric_leak(value, privates):
                raise FirewallLeak(
                    f"Numeric leak: value {value} pence matches a private value",
                    numeric_pence=value,
                )


def filter_settlement_terms(
    settlement: dict[str, str],
    private_numerics_pence: Iterable[int] = (),
    private_strings: Iterable[str] = (),
) -> None:
    """No-op structural exemption for proposed settlement terms.

    Proposed settlements legitimately approach private reservation values;
    they are the mediator's intended output and pass the filter by design.
    This function exists as a schema-aware marker — callers must route
    settlement-shaped data through here rather than through
    `filter_rationale_text`.
    """
    return None


# ---------------------------------------------------------------------------
# Log-entry redaction (addendum D8)
# ---------------------------------------------------------------------------
from src.logger import PrivacyTag   # imported here, not at top, to keep the
                                     # module's primary API (filter_*) crisply
                                     # above the secondary log-redaction API.


_PRIVATE_TAGS = {
    PrivacyTag.PRIVATE_A.value,
    PrivacyTag.PRIVATE_B.value,
    PrivacyTag.PRIVATE_BOTH.value,
}


def _placeholder_for(value, tag: str) -> dict:
    """Produce a typed, structure-preserving placeholder."""
    if isinstance(value, bool):
        return {"value": f"<redacted:{tag}>", "type": "bool"}
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return {"value": f"<redacted:{tag}>", "type": "number"}
    if isinstance(value, str):
        return {"value": f"<redacted:{tag}>", "type": "string", "length": len(value)}
    if isinstance(value, list):
        return {"value": f"<redacted:{tag}>", "type": "list", "length": len(value)}
    if isinstance(value, dict):
        return {"value": f"<redacted:{tag}>", "type": "dict", "key_count": len(value)}
    return {"value": f"<redacted:{tag}>", "type": "unknown"}


def redact_log_entry(entry: dict) -> dict:
    """Return a redacted copy of `entry` suitable for `audit.log.jsonl`.

    Fields tagged with private privacy classes are replaced by typed placeholders
    that preserve shape. firewall_violation records pass through verbatim
    (minus the `_privacy` tag itself, which is metadata).
    """
    privacy = entry.get("_privacy", {})
    is_violation = any(
        v == PrivacyTag.FIREWALL_VIOLATION.value for v in privacy.values()
    )
    out: dict = {}
    for key, value in entry.items():
        if key == "_privacy":
            continue
        tag = privacy.get(key, PrivacyTag.PUBLIC.value)
        if is_violation or tag not in _PRIVATE_TAGS:
            out[key] = value
        else:
            out[key] = _placeholder_for(value, tag)
    return out
