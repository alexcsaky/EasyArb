import pytest
from pydantic import ValidationError

from src.models import IssueType, OutcomeValue, Party


def test_party_enum_has_a_and_b():
    assert Party.A.value == "A"
    assert Party.B.value == "B"


def test_issue_type_enum_values():
    assert IssueType.MONETARY_ANCHOR.value == "monetary_anchor"
    assert IssueType.DERIVED.value == "derived"


def test_outcome_value_wraps_string_or_int():
    v1 = OutcomeValue.from_raw("yes")
    assert v1.as_key() == "yes"
    v2 = OutcomeValue.from_raw(12000)
    assert v2.as_key() == "12000"


def test_outcome_value_rejects_floats():
    with pytest.raises(ValidationError):
        OutcomeValue.from_raw(12000.5)


def test_outcome_value_rejects_bools():
    with pytest.raises(ValidationError):
        OutcomeValue.from_raw(True)
    with pytest.raises(ValidationError):
        OutcomeValue.from_raw(False)
