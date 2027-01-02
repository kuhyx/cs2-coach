"""The e2e a ship need not run again: it passed on this very tree, in this worktree.

2027-01-02: coverage failed after a 286 s peeks e2e had passed; the ship of the same commit ran all of it again. Each
pass is noted as "<name> <played()>" in the ship's log folder; a change of tests, the app or the docs alone keeps it (the
same day: nine drills passed, then a unit test's clock failed). Only a clean checkout (nothing unstaged) counts, and the
DLL is still the tested one (ship.deploy_tested: the slot's build, or the same sources built again).
"""
from __future__ import annotations

import hashlib
import re
import subprocess
from pathlib import Path

FILE = "e2e-passed"
KEEP = 50  # lines
UNPLAYED = re.compile(r"(tests|app|guard|shield|systemd|\.githooks)/|tools/ship\w*\.py$|[^/]+\.md$")  # no e2e reads these


def tree(repo: Path) -> str | None:
    """played() of what is staged (HEAD when nothing is), None with unstaged changes: an e2e plays those too."""
    if subprocess.run(["git", "diff", "--quiet"], cwd=repo, check=False).returncode:
        return None
    r = subprocess.run(["git", "write-tree"], cwd=repo, capture_output=True, text=True, check=False)
    return played(repo, r.stdout.strip()) if r.returncode == 0 else None


def played(repo: Path, at: str) -> str | None:
    """A hash of the files of tree (or commit) `at` an e2e can read: their modes, blobs and paths."""
    r = subprocess.run(["git", "ls-tree", "-r", at], cwd=repo, capture_output=True, text=True, check=False)
    lines = [ln for ln in r.stdout.splitlines() if not UNPLAYED.match(ln.partition("\t")[2])]
    return hashlib.sha1("\n".join(lines).encode()).hexdigest() if lines else None  # nosemgrep: insecure-hash-algorithm-sha1 -- a content id or cache key, not security


def _lines(logs: Path) -> list[str]:
    f = logs / FILE
    return f.read_text().splitlines() if f.exists() else []


def note(logs: Path, name: str, at: str | None) -> None:
    """`name` passed on tree `at`; only an e2e is kept."""
    if at and name.startswith("e2e-"):
        (logs / FILE).write_text("\n".join([*_lines(logs), f"{name} {at}"][-KEEP:]) + "\n")


def left(cmds: dict[str, list[str]], logs: Path, at: str | None, say=print) -> dict[str, list[str]]:
    """`cmds` less each e2e that passed on tree `at` and whose log (its slot) is still there; one that deploys runs."""
    done = [n for n, c in cmds.items() if at and "--deploy" not in c and f"{n} {at}" in _lines(logs) and (logs / f"{n}.log").exists()]
    if done:
        say(f"passed on this very tree before, not run again: {', '.join(done)}")
    return {n: c for n, c in cmds.items() if n not in done}
