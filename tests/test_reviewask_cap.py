"""reviewask.ask: a review's claude run gets a context cap above kuhy's 120k of settings.json, below the 200k window less
one Read (reviews 1797865499 and 1797866339 were stopped at 133k and 126k and answered with nothing)."""
from __future__ import annotations

import json
from types import SimpleNamespace

from coach import reviewask as A


def _run(monkeypatch) -> dict:
    seen: dict = {}

    def run(argv, **kw):
        seen["argv"], seen["env"] = argv, kw.get("env", {})
        return SimpleNamespace(stdout=json.dumps({"result": '{"summary": "ok"}', "subtype": "success"}), stderr="")

    monkeypatch.setattr(A.subprocess, "run", run)
    return seen


def test_the_review_run_is_capped_at_170k_by_a_settings_flag(monkeypatch) -> None:
    seen = _run(monkeypatch)
    assert A.ask("Review the session.") == {"summary": "ok"}
    argv = seen["argv"]
    env = json.loads(argv[argv.index("--settings") + 1])["env"]
    assert env == {"CC_CONTINUE_CAP": A.REVIEW_CAP}
    assert 120_000 < int(A.REVIEW_CAP) <= 200_000 - 25_000  # above kuhy's settings cap; the window less one Read
    assert seen["env"]["CC_CONTINUE"] == "0"


def test_the_review_run_is_headless_so_the_stop_hooks_keep_its_json(monkeypatch) -> None:
    """A shell of kuhy's says CLAUDE_CODE_ENTRYPOINT=cli; the run must not inherit it (review 1797865499: the manual-steps
    Stop hook blocked the JSON reply and the run's last reply had none)."""
    monkeypatch.setenv("CLAUDE_CODE_ENTRYPOINT", "cli")
    monkeypatch.setenv("TODOIMPL_RUN_DIR", "/home/kuhy/.cache/todoImplementer/1a0b134a-0")  # a card's shell: not headless
    seen = _run(monkeypatch)
    assert A.ask("Review the session.") == {"summary": "ok"}
    assert seen["env"]["CLAUDE_CODE_ENTRYPOINT"] == "sdk-cli"
    assert "TODOIMPL_RUN_DIR" not in seen["env"]


def test_a_run_with_no_object_says_why(monkeypatch) -> None:
    def run(argv, **kw):
        return SimpleNamespace(stdout=json.dumps({"result": "", "subtype": "success", "num_turns": 36}), stderr="")

    monkeypatch.setattr(A.subprocess, "run", run)
    assert A.ask("x") is None
    assert A.WHY["error"] == "no JSON object in Claude's answer (success, 36 turns): empty"
