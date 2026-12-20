"""coach.changerevert: a thumbs-down change reverted and shipped from the coach, or an agent task."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path
from unittest import mock

import pytest

from coach import changerevert as CR, changes, ideas, plan

SHA = "1234567890ab" + "c" * 28


def cp(rc: int = 0, out: str = "", err: str = "") -> subprocess.CompletedProcess:
    return subprocess.CompletedProcess([], rc, out, err)


@pytest.fixture()
def down(monkeypatch: pytest.MonkeyPatch) -> list[list[str]]:
    changes.mark(SHA, rating="down", note="the [1797593309-7] take-back is wrong", t=1797700000.0, drill="flashes",
                 title="TOO FAST [1797593309-7]", state="reverting")
    calls: list[list[str]] = []
    monkeypatch.setattr(ideas, "ensure", lambda: "none")
    return calls


def fake(calls: list, fail: tuple = (), out: str = "") -> mock._patch:
    def run(cmd: list[str], cwd: Path, timeout: float = 0) -> subprocess.CompletedProcess:
        calls.append(cmd)
        return cp(1 if any(f in " ".join(cmd) for f in fail) else 0, out, "boom")
    return mock.patch.object(CR, "_run", side_effect=run)


def test_a_revert_ships_and_goes_live(down: list) -> None:
    with fake(down, fail=("diff --cached",)):
        assert CR.run(SHA) == "live"
    ship = next(c for c in down if "tools/ship.py" in c)
    msg = ship[ship.index("-m") + 1]
    assert "--deploy" in ship and "[" not in msg and "1797593309-7" in msg and msg.startswith('Revert 1234567890ab "')
    assert ["git", "revert", "--no-commit", SHA] in down and down[-1][:4] == ["git", "branch", "-q", "-D"]
    assert changes.ratings()[SHA]["state"] == "live"


def test_a_revert_with_nothing_left_is_live(down: list) -> None:
    (CR.WORK / SHA[:12]).mkdir(parents=True)  # a dead worktree of an earlier try goes first
    with fake(down):
        assert CR.run(SHA) == "live"
    assert not any("tools/ship.py" in c for c in down) and "undone already" in changes.ratings()[SHA]["why"]
    assert any(c[:3] == ["git", "worktree", "remove"] for c in down[:3])


def test_a_conflict_is_an_agent_task(down: list) -> None:
    with fake(down, fail=("--no-commit",)):
        assert CR.run(SHA) == "failed"
    assert ["git", "revert", "--abort"] in down and "needs a hand" in changes.ratings()[SHA]["why"]
    p = plan.load()[0]["drill_changes"][0]
    assert p["drill"] == plan.LANE and "[" not in p["title"] + p["why"] and SHA in p["change"]


def test_a_failed_ship_keeps_its_tail(down: list) -> None:
    with fake(down, fail=("tools/ship.py", "diff --cached"), out="e2e failed"):
        assert CR.run(SHA) == "failed"
    assert changes.ratings()[SHA]["why"].startswith("the ship failed: e2e failed")


def test_no_worktree_fails(down: list, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(plan, "add", mock.Mock(side_effect=ValueError))  # a task that cannot be queued: still failed
    with fake(down, fail=("worktree add",)):
        assert CR.run(SHA) == "failed"
    assert changes.ratings()[SHA]["why"] == "no worktree: boom"


def test_only_a_down_is_reverted() -> None:
    assert CR.run(SHA) == "not rated down"


def test_queue_and_run(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.undo()
    monkeypatch.setenv("GIT_DIR", "/x")
    with mock.patch.object(CR.subprocess, "run", return_value=cp()) as run:
        assert CR.queue(SHA)
    assert f"--unit=cs2-coach-revert-{SHA[:12]}" in run.call_args[0][0]
    env = run.call_args[1]["env"]
    assert "GIT_DIR" not in env and ".local/bin" in env["PATH"] and env["CS2COACH_TEST_SLOTS"] == "9"
    with mock.patch.object(CR.subprocess, "run", side_effect=subprocess.TimeoutExpired("x", 1)):
        assert not CR.queue(SHA)


def test_main(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture) -> None:
    assert CR.main([]) == 2
    monkeypatch.setattr(CR, "run", lambda sha: "live")
    assert CR.main([SHA]) == 0
    monkeypatch.setattr(CR, "run", lambda sha: "failed")
    assert CR.main([SHA]) == 1 and "failed" in capsys.readouterr().out
    monkeypatch.setattr(CR.sys, "argv", ["x"])
    assert CR.main() == 2


def test_message_has_no_brackets() -> None:
    m = CR.message(SHA, {"title": "[1-2] x", "note": "[y]"})
    assert "[" not in m and "]" not in m and json.dumps(m)
