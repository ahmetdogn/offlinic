"""Regression test: the Gemini judge score must come from a bare digit, never from triage JSON."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_eval import parse_judge_score  # noqa: E402


def test_bare_digit_is_a_score():
    assert parse_judge_score("4") == 4
    assert parse_judge_score(" 5.\n") == 5
    assert parse_judge_score("**3**") == 3


def test_triage_json_is_not_a_score():
    # Bug before the fix: the judge prompt went through the triage system prompt, Gemini answered
    # with triage JSON and the first digit of "frist": "2026-..." was counted as score 2.
    assert parse_judge_score('{"kategorie": "Termin", "frist": "2026-12-01"}') is None
    assert parse_judge_score("") is None
    assert parse_judge_score("6") is None
    assert parse_judge_score("Note: 4") is None
