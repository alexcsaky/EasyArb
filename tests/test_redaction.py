import pytest

from src.redaction import FirewallLeak, filter_rationale_text, filter_settlement_terms


def test_filter_catches_exact_numeric_match():
    text = "Both parties found value in the proposal; a figure of 8500 was key."
    with pytest.raises(FirewallLeak):
        filter_rationale_text(text, private_numerics_pence=[850000])  # 8500.00 = 850000 pence


def test_filter_catches_rounded_numeric_match():
    # Private reservation = 849900 pence (£8499). Output says £8500 — within £100 rounding.
    text = "The figure of 8500 matches both parties' comfort."
    with pytest.raises(FirewallLeak):
        filter_rationale_text(text, private_numerics_pence=[849900])


def test_filter_catches_half_percent_tolerance_match():
    # Private = £10,000 = 1_000_000 pence. Output says "10025" → £10,025 = 1_002_500 pence.
    # Difference = 2_500 pence = 0.25% < 0.5% → leak.
    text = "The amount was 10025."
    with pytest.raises(FirewallLeak):
        filter_rationale_text(text, private_numerics_pence=[1000000])


def test_filter_catches_comma_separated_thousands():
    """A rationale using '£8,500' must still be caught against private 850000 pence."""
    text = "The agreed figure of £8,500 was consistent with both parties' ranges."
    with pytest.raises(FirewallLeak):
        filter_rationale_text(text, private_numerics_pence=[850000])


def test_filter_passes_when_no_overlap():
    text = "Both parties agreed on a fair settlement within their respective ranges."
    filter_rationale_text(text, private_numerics_pence=[849900])   # must not raise


def test_filter_catches_string_substring_ci():
    text = "The Retainer Resumption framework fits both parties."
    with pytest.raises(FirewallLeak):
        filter_rationale_text(text, private_strings=["retainer resumption"])


def test_filter_ignores_strings_under_min_length():
    text = "yes"
    filter_rationale_text(text, private_strings=["yes"])   # len < 4, ignored


def test_filter_is_exempt_on_settlement_fields():
    """A settlement term that happens to match a private reservation must pass."""
    settlement = {"payment_amount": "8500", "written_release": "yes"}
    # Even though 8500 matches Party B's private reservation, this is a legit settlement.
    filter_settlement_terms(settlement, private_numerics_pence=[850000])   # must not raise


# ---------------------------------------------------------------------------
# Log redaction tests (D8)
# ---------------------------------------------------------------------------
from src.logger import PrivacyTag
from src.redaction import redact_log_entry


def test_redact_log_entry_replaces_private_fields():
    entry = {
        "event": "elicitation_complete",
        "timestamp": "2026-04-23T12:00:00Z",
        "party": "A",
        "utility_total_pence": 1_200_000,
        "_privacy": {
            "utility_total_pence": PrivacyTag.PRIVATE_A.value,
            "party": PrivacyTag.PUBLIC.value,
            "event": PrivacyTag.PUBLIC.value,
            "timestamp": PrivacyTag.PUBLIC.value,
        },
    }
    redacted = redact_log_entry(entry)
    assert redacted["party"] == "A"
    assert redacted["event"] == "elicitation_complete"
    assert redacted["utility_total_pence"] == {
        "value": "<redacted:private_a>",
        "type": "number",
    }


def test_redact_log_entry_preserves_firewall_violation_verbatim():
    entry = {
        "type": "firewall_violation",
        "attempted_at": "2026-04-23T12:05:00Z",
        "violating_content": "The figure of 8500 was key.",
        "matched_private_field": "delegate_b.submission.utility.payment_amount.reservation_value",
        "_privacy": {"type": PrivacyTag.FIREWALL_VIOLATION.value},
    }
    redacted = redact_log_entry(entry)
    assert redacted["violating_content"] == "The figure of 8500 was key."
    assert "_privacy" not in redacted


def test_redact_string_field_preserves_length_hint():
    entry = {
        "raw_note": "confidential message",
        "_privacy": {"raw_note": PrivacyTag.PRIVATE_A.value},
    }
    redacted = redact_log_entry(entry)
    assert redacted["raw_note"]["type"] == "string"
    assert redacted["raw_note"]["length"] == len("confidential message")
    assert redacted["raw_note"]["value"] == "<redacted:private_a>"
