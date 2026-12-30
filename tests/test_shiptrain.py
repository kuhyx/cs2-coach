"""tools/shiptrain.py: several commits go out as they are, with one e2e and one coverage."""
from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from tools import shiptrain as T


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=True).stdout.strip()


def commit(repo: Path, name: str, text: str, message: str) -> str:
    (repo / name).parent.mkdir(parents=True, exist_ok=True)
    (repo / name).write_text(text)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", message)
    return git(repo, "rev-parse", "HEAD")


@pytest.fixture
def wt(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A clone tracking origin/main, as a lane's worktree is."""
    for k, v in {"GIT_CONFIG_GLOBAL": "/dev/null", "GIT_AUTHOR_NAME": "a", "GIT_AUTHOR_EMAIL": "a@b",
                 "GIT_COMMITTER_NAME": "a", "GIT_COMMITTER_EMAIL": "a@b"}.items():
        monkeypatch.setenv(k, v)
    for k in ("GIT_DIR", "GIT_INDEX_FILE", "GIT_WORK_TREE"):  # set when a hook runs the tests
        monkeypatch.delenv(k, raising=False)
    up, wt = tmp_path / "up", tmp_path / "wt"
    subprocess.run(["git", "init", "-q", "-b", "main", str(up)], check=True)
    commit(up, "a.txt", "1\n", "first")
    subprocess.run(["git", "clone", "-q", str(up), str(wt)], check=True)
    monkeypatch.setattr(T.ship, "REPO", wt)
    monkeypatch.setattr(T.ship, "drills_touched", lambda files: ["nades"] if "b.txt" in files else [])
    monkeypatch.setattr(T.ship, "coverage", lambda: {"coverage": ["cov"]})
    return wt


@pytest.fixture
def shipped(monkeypatch: pytest.MonkeyPatch) -> list[tuple[dict[str, list[str]], bool]]:
    calls: list[tuple[dict[str, list[str]], bool]] = []
    monkeypatch.setattr(T.ship, "ship", lambda cmds, deploy, say: calls.append((cmds, deploy)) or True)
    return calls


def branch(wt: Path, name: str, file: str, text: str) -> str:
    """One idea's commit on its own branch off the upstream."""
    git(wt, "checkout", "-q", "-b", name, "origin/main")
    c = commit(wt, file, text, f"idea {name}")
    git(wt, "checkout", "-q", "main")
    return c


def test_two_commits_ship_as_they_are_with_one_e2e(wt: Path, shipped: list) -> None:
    a, b, said = branch(wt, "x", "b.txt", "x\n"), branch(wt, "y", "c.txt", "y\n"), []
    assert T.main(["--deploy", a, b], said.append) == 0
    assert git(wt, "log", "--format=%s", "origin/main..HEAD").splitlines() == ["idea y", "idea x"]
    (cmds, deploy), = shipped
    assert deploy
    assert set(cmds) == {"commit", "e2e-nades"}
    assert cmds["commit"] == ["cov"]


def test_an_empty_commit_that_only_closes_an_idea_goes_along(wt: Path, shipped: list) -> None:
    git(wt, "commit", "-q", "--allow-empty", "-m", "Skip x")
    empty = git(wt, "rev-parse", "HEAD")
    git(wt, "reset", "-q", "--hard", "origin/main")
    assert T.main([empty, branch(wt, "y", "c.txt", "y\n")], print) == 0
    assert git(wt, "log", "--format=%s", "origin/main..HEAD").splitlines() == ["idea y", "Skip x"]


def test_a_conflict_stops_and_names_the_file_and_the_rest(wt: Path, shipped: list) -> None:
    a, b, c = branch(wt, "x", "a.txt", "x\n"), branch(wt, "y", "a.txt", "y\n"), branch(wt, "z", "c.txt", "z\n")
    said: list[str] = []
    assert T.main([a, b, c], said.append) == 1
    assert "a.txt" in said[-1]
    assert said[-1].endswith(f"run again with {c}")
    assert not shipped


def test_run_again_without_commits_ships_what_is_there(wt: Path, shipped: list) -> None:
    commit(wt, "c.txt", "y\n", "idea y")
    assert T.main([], lambda _: None) == 0
    assert len(shipped) == 1
    assert set(shipped[0][0]) == {"commit"}


def test_refused_with_changes_an_option_or_nothing_to_ship(wt: Path, shipped: list) -> None:
    assert T.main([], lambda _: None) == 1
    assert T.main(["--drill"], lambda _: None) == 1
    (wt / "a.txt").write_text("2\n")
    assert T.main([], lambda _: None) == 1
    assert not shipped


def test_an_upstream_that_does_not_rebase_ships_nothing(wt: Path, shipped: list, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(T.ship, "rebase", lambda say: False)
    assert T.main(["abc"], lambda _: None) == 1
    assert not shipped
