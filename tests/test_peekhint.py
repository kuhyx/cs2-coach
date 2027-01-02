"""coach.peekhint: the hint is gone, no e2e row says one."""
from __future__ import annotations

from coach import peekhint


def test_rows_without_a_hint_pass() -> None:
    assert dict(peekhint.checks([{"result": "won"}]))[peekhint.GONE]


def test_an_old_plugin_or_no_rows_fail() -> None:
    assert not dict(peekhint.checks([]))[peekhint.GONE]
    assert not dict(peekhint.checks([{"result": "lost", "hint": False}]))[peekhint.GONE]
    assert not dict(peekhint.checks([{"result": "won", "hint_said": "Green: you, red: him"}]))[peekhint.GONE]
