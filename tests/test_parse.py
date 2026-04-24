import json

import pytest

from src._parse import extract_json


def test_pure_json_passes_through():
    assert extract_json('{"a": 1}') == {"a": 1}


def test_strips_markdown_code_fence():
    text = 'Here is the result:\n```json\n{"settlement_summary": "ok"}\n```\nLet me know.'
    assert extract_json(text) == {"settlement_summary": "ok"}


def test_strips_bare_triple_backtick_fence():
    text = '```\n{"x": [1, 2, 3]}\n```'
    assert extract_json(text) == {"x": [1, 2, 3]}


def test_falls_back_to_braces_when_no_fence():
    text = 'Here you go: {"k": "v"} — hope that helps.'
    assert extract_json(text) == {"k": "v"}


def test_raises_when_no_json_extractable():
    with pytest.raises(json.JSONDecodeError):
        extract_json("I cannot help with that request.")


def test_error_includes_snippet_for_diagnosis():
    try:
        extract_json("totally not json here at all")
    except json.JSONDecodeError as e:
        assert "totally not json" in str(e)
