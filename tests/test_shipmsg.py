"""tools/shipmsg.py: ship.py -m with nothing staged never pushes a local commit under another message (e102c9c)."""
from __future__ import annotations

import importlib.util
import os
import subprocess
from pathlib import Path
from unittest import mock

import pytest

REPO = Path(__file__).resolve().parent.parent
_SPEC = importlib.util.spec_from_file_location("ship", REPO / "tools" / "ship.py")
S = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(S)
M = S.shipmsg


def _git(wt: Path, *a: str) -> str:
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=wt, check=True,
                          capture_output=True, text=True).stdout.strip()


@pytest.fixture
def wt(tmp_path: Path, monkeypatch) -> Path:
    """A clone tracking its upstream's main, one commit pushed (no GIT_* of a running commit hook)."""
    for k in [k for k in os.environ if k.startswith("GIT_")]:
        monkeypatch.delenv(k)
    _git(tmp_path, "init", "-q", "--bare", "-b", "main", "up.git")
    _git(tmp_path, "clone", "-q", "up.git", "wt")
    w = tmp_path / "wt"
    (w / "a.txt").write_text("a\n")
    _git(w, "add", "a.txt")
    _git(w, "commit", "-q", "-m", "base")
    _git(w, "push", "-q", "-u", "origin", "HEAD:main")
    return w


def _commit(w: Path, name: str, message: str) -> None:
    (w / name).write_text(name)
    _git(w, "add", name)
    _git(w, "commit", "-q", "-m", message)


def test_norm_is_what_git_commit_m_keeps() -> None:
    assert M.norm("\n\nsubject  \n\n\n\nbody \n\n") == "subject\n\nbody"


def test_a_commit_that_has_the_m_message_ships_as_it_is(wt: Path) -> None:
    _commit(wt, "b.txt", "Strafe drill: x\n\nTests: y")
    head, said = _git(wt, "rev-parse", "HEAD"), []
    assert M.squash("Strafe drill: x  \n\nTests: y\n", wt, said.append) is False
    assert _git(wt, "rev-parse", "HEAD") == head and said == []


def test_a_wip_commit_is_squashed_for_the_m_commit(wt: Path) -> None:
    base = _git(wt, "rev-parse", "HEAD")
    _commit(wt, "b.txt", "wip: strafe e2e speed")  # e102c9c
    head, said = _git(wt, "rev-parse", "--short", "HEAD"), []
    assert M.squash("Strafe drill self-test: faster", wt, said.append) is True
    assert _git(wt, "rev-parse", "HEAD") == base
    assert _git(wt, "diff", "--cached", "--name-only") == "b.txt"
    assert len(said) == 1 and '"wip: strafe e2e speed"' in said[0] and f"undo: git reset --soft {head}" in said[0]


def test_several_commits_become_one_even_when_the_last_has_the_m_message(wt: Path) -> None:
    base = _git(wt, "rev-parse", "HEAD")
    _commit(wt, "b.txt", "wip")
    _commit(wt, "c.txt", "the message")
    said: list[str] = []
    assert M.squash("the message", wt, said.append) is True
    assert _git(wt, "rev-parse", "HEAD") == base and _git(wt, "diff", "--cached", "--name-only").split() == ["b.txt", "c.txt"]
    assert "the 2 commit(s)" in said[0]


def test_no_upstream_fails_and_changes_nothing(wt: Path) -> None:
    _git(wt, "branch", "--unset-upstream")
    head, said = _git(wt, "rev-parse", "HEAD"), []
    assert M.local_messages(wt) is None
    assert M.squash("x", wt, said.append) is None
    assert _git(wt, "rev-parse", "HEAD") == head and "not shipped" in said[0]


def test_main_commits_a_squashed_change_with_the_m_message() -> None:
    said: list[str] = []
    with mock.patch.object(S, "staged", return_value=[]), mock.patch("builtins.print", side_effect=lambda *a: said.append(" ".join(a))), \
            mock.patch.object(S, "unpushed", return_value=(1, ["plugins/TradeDrill/A.cs"])), \
            mock.patch.object(M, "squash", return_value=True) as sq, mock.patch.object(S, "ship", return_value=True) as sh:
        assert S.main(["-m", "real", "--deploy"]) == 0
        assert sq.call_args[0][:2] == ("real", S.REPO)
        cmds, deploy = sh.call_args[0]
        assert (cmds["commit"], list(cmds)[1:], deploy) == (["git", "commit", "-q", "-m", "real"], ["e2e-trade"], True)
        assert said[-1] == "commit + e2e at once: trade"
        S.unpushed.return_value = (1, [])  # an empty commit made by hand under another message
        assert S.main(["-m", "real"]) == 0
        assert sh.call_args[0] == ({"commit": ["git", "commit", "-q", "-m", "real", "--allow-empty"]}, False)
        sq.return_value = None  # the squash failed: nothing shipped
        sh.reset_mock()
        assert S.main(["-m", "real"]) == 1
        sh.assert_not_called()
