"""coach.ideamarks: which ideas origin/main's commits mark done or skipped, and which only a branch has."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path
from unittest import mock

import pytest

from coach import ideamarks as M

MARKS, UNSHIPPED = M.marks, M.unshipped  # the real ones: conftest stubs them


def test_marks_from_commit_messages() -> None:
    log = ("abc\x01origin/main\x012 days ago\x00Fix x ([12-3])\n\nSkip [4-0]: done by 12-3\n[a-b]\x1e\n"
           "old\x01origin/main\x013 days ago\x00[12-3] first try\n[4-0] then\x1e\n")
    with mock.patch.object(M.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, log, "")):
        assert MARKS() == {"12-3": "Done: abc", "4-0": "Skipped (abc: Skip [4-0]: done by 12-3)"}
    with mock.patch.object(M.subprocess, "run", side_effect=OSError):
        assert MARKS() == {}


def test_no_test_sees_a_commit_hooks_repo() -> None:
    """GIT_DIR wins over -C: with the hook's, git() below wrote to the real repo (2026-12-22)."""
    assert not [k for k in os.environ if k.startswith("GIT_")]


def git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(cwd), "-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.hooksPath=/dev/null",
                    *args], check=True, capture_output=True)


def test_a_commit_on_a_branch_is_not_done(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The real git: only origin/main marks an idea done; one on a branch only is named with its branch."""
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "commit", "-q", "--allow-empty", "-m", "Shipped [1-0]")
    git(tmp_path, "update-ref", "refs/remotes/origin/main", "HEAD")
    git(tmp_path, "checkout", "-q", "-b", "todo/a")
    git(tmp_path, "commit", "-q", "--allow-empty", "-m", "Again [1-0]\n\nSkip [1-1]: no\n[1-2] too")
    monkeypatch.setattr(M, "ROOT", tmp_path)
    with monkeypatch.context() as hook:
        hook.setenv("GIT_DIR", str(tmp_path / "elsewhere"))  # a commit hook's: ROOT's repo is read all the same
        done = MARKS()
    assert list(done) == ["1-0"] and done["1-0"].startswith("Done: ")
    got = UNSHIPPED(done)
    assert list(got) == ["1-1", "1-2"] and " on todo/a, " in got["1-1"] and got["1-1"].endswith("ago")
    git(tmp_path, "update-ref", "refs/remotes/origin/main", "HEAD")  # pushed
    done = MARKS()
    assert done["1-1"].startswith("Skipped (") and done["1-2"].startswith("Done: ") and UNSHIPPED(done) == {}
