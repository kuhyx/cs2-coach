"""tools/shippassed.py: an e2e that passed on this very tree is not run again by the next ship."""
from __future__ import annotations

import importlib.util
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
_SPEC = importlib.util.spec_from_file_location("ship_passed", REPO / "tools" / "ship.py")
S = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(S)
P = S.shippassed


@pytest.fixture
def repo(tmp_path, monkeypatch):
    for k in ("GIT_DIR", "GIT_INDEX_FILE", "GIT_WORK_TREE"):
        monkeypatch.delenv(k, raising=False)
    r = tmp_path / "r"
    r.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=r, check=True)
    (r / "a").write_text("1")
    subprocess.run(["git", "add", "a"], cwd=r, check=True)
    return r


def test_tree_is_what_is_staged_and_none_with_unstaged_changes(repo) -> None:
    one = P.tree(repo)
    assert one and len(one) >= 40
    (repo / "a").write_text("2")
    assert P.tree(repo) is None
    subprocess.run(["git", "add", "a"], cwd=repo, check=True)
    two = P.tree(repo)
    assert two not in (None, one)
    (repo / "tests").mkdir()
    (repo / "tests" / "t.py").write_text("x")
    (repo / "README.md").write_text("x")
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    assert P.tree(repo) == two  # no e2e reads a test or a doc
    assert P.played(repo, "nothing") is None


def test_only_an_e2e_on_the_same_tree_with_its_log_is_left_out(tmp_path) -> None:
    said: list[str] = []
    cmds = {"commit": ["c"], "e2e-a": ["a"], "e2e-b": ["b"]}
    for n in ("commit", "e2e-a", "e2e-b"):
        P.note(tmp_path, n, "t1")
    P.note(tmp_path, "e2e-a", None)
    (tmp_path / "e2e-a.log").write_text("")
    assert P.left(cmds, tmp_path, "t1", said.append) == {"commit": ["c"], "e2e-b": ["b"]}  # b: no log, its slot unknown
    assert "not run again: e2e-a" in said[0]
    assert P.left(cmds, tmp_path, "t2") == cmds and P.left(cmds, tmp_path, None) == cmds
    deploys = {"e2e-a": ["a", "--deploy"]}
    assert P.left(deploys, tmp_path, "t1") == deploys
    for i in range(P.KEEP):
        P.note(tmp_path, "e2e-b", str(i))
    assert P.left(cmds, tmp_path, "t1") == cmds  # long ago


def test_the_second_ship_of_a_tree_runs_only_what_failed(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(S, "logdir", lambda: tmp_path)
    monkeypatch.setattr(P, "tree", lambda _repo: "t")
    ran = tmp_path / "ran"
    cmds = {"e2e-a": ["sh", "-c", f"echo a >> {ran}"], "coverage": ["sh", "-c", f"echo c >> {ran}; exit 1"]}
    assert not S.run_all(cmds, say=lambda _s: None)
    assert sorted(ran.read_text().split()) == ["a", "c"]
    assert not S.run_all(cmds, say=lambda _s: None)
    assert sorted(ran.read_text().split()) == ["a", "c", "c"]
