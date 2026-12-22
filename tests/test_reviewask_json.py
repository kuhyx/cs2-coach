"""reviewask.first_object: the JSON object of Claude's answer, whatever surrounds it (week plan 1797945237)."""
from __future__ import annotations

import json

import pytest

from coach import reviewask as A

PLAN = {"report": "# Plan\n1. {x} a fault", "drill_changes": [{"drill": "dm", "why": "Plan reports/x.md: 3 of 4"}]}


def test_an_object_with_braces_after_it_still_parses() -> None:
    res = json.dumps(PLAN) + "\n\nNotes: the items follow the shape {drill, title}. {\"a\": 1}"
    with pytest.raises(json.JSONDecodeError, match="Extra data"):
        json.loads(res[res.index("{"):res.rindex("}") + 1])  # the old cut
    assert A.first_object(res) == PLAN


def test_prose_and_fences_around_it() -> None:
    assert A.first_object("Here is {the plan}:\n```json\n" + json.dumps(PLAN) + "\n```\nbye {}") == PLAN
    assert A.first_object('{"a": [1]} ') == {"a": [1]}


def test_no_object_raises_the_decode_error() -> None:
    with pytest.raises(json.JSONDecodeError):
        A.first_object("{1: 2}")
    with pytest.raises(ValueError):
        A.first_object("[1, 2]")
