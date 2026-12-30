"""reviewask.ask at the context cap: the stopped run is resumed once and answers (all eight session reviews of
2026-12-28..30 were stopped at 170k and ended with nothing)."""
from __future__ import annotations

import json
from types import SimpleNamespace

from coach import reviewask as A

STOPPED = {"result": "", "subtype": "success", "num_turns": 86, "session_id": "s-1", "terminal_reason": "hook_stopped"}
DONE = {"result": '{"summary": "ok"}', "subtype": "success", "num_turns": 1, "terminal_reason": "completed"}


def _claude(monkeypatch, *answers: dict) -> list[tuple[list[str], dict]]:
    """A fake claude that gives `answers` in turn; (argv, run's keywords) of each call."""
    seen: list = []

    def run(argv, **kw):
        seen.append((argv, kw))
        return SimpleNamespace(stdout=json.dumps(answers[len(seen) - 1]), stderr="")

    monkeypatch.setattr(A.subprocess, "run", run)
    return seen


def _cap(argv: list[str]) -> int:
    return int(json.loads(argv[argv.index("--settings") + 1])["env"]["CC_CONTINUE_CAP"])


def test_a_run_stopped_at_the_cap_is_resumed_and_answers(monkeypatch) -> None:
    seen = _claude(monkeypatch, STOPPED, DONE)
    assert A.ask("Review the session.") == {"summary": "ok"} and A.WHY["error"] is None
    (first, kw1), (second, kw2) = seen
    assert second[-2:] == ["--resume", "s-1"] and kw2["input"] == A.ANSWER_NOW
    assert _cap(second) == int(A.RESUME_CAP) > _cap(first)  # the same cap would block the resume's prompt
    at = first.index("--settings") + 1
    assert first[:at] + first[at + 1:] == second[:at] + second[at + 1:-2]  # else the same run: its prompt cache
    assert kw2["env"] == kw1["env"] and kw2["cwd"] == kw1["cwd"]


def test_a_resume_with_no_object_says_so_and_is_not_resumed_again(monkeypatch) -> None:
    seen = _claude(monkeypatch, STOPPED, STOPPED | {"num_turns": 1})
    assert A.ask("x") is None and len(seen) == 2
    assert A.WHY["error"] == "no JSON object in Claude's answer (success, 1 turns, resumed at the cap): empty"


def test_a_finished_run_is_not_resumed(monkeypatch) -> None:
    seen = _claude(monkeypatch, DONE | {"result": "I could not.", "session_id": "s-2"})
    assert A.ask("x") is None and len(seen) == 1


def test_every_run_is_told_to_grep_source_outside_the_15_kb_prompt(monkeypatch) -> None:
    seen = _claude(monkeypatch, DONE)
    assert A.ask("x") == {"summary": "ok"}
    argv, kw = seen[0]
    assert argv[argv.index("--append-system-prompt") + 1] == A.SPARE and "Grep" in A.SPARE
    assert kw["input"] == "x"
