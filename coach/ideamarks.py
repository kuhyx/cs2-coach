"""Which session-review ideas (coach.ideas) are in the drills: read from the commit messages, where "[<id>]" marks
an idea done and a line "Skip [<id>]: why" skipped.

marks() reads origin/main only. Until 2026-12-22 it read every branch, so that a worktree's commit counted at
once; a commit that never shipped then counted as done for good. unshipped() names those instead: the board task
is told the branch to ship, and `python -m coach.ideas next` hands them out last (most are being shipped).
"""
from __future__ import annotations

import re
import subprocess

from coach.paths import ROOT
from coach.wtdata import no_git_env


def _named(*args: str) -> list[tuple[list[str], str, str]]:
    """(the commit's fields, a line of its message, a change id that line names), newest commit first."""
    try:
        log = subprocess.run(["git", "-C", str(ROOT), "log", *args, "--format=%h%x01%S%x01%cr%x00%B%x1e"],
                             capture_output=True, text=True, check=False, timeout=30, env=no_git_env()).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    parts = [c.strip().partition("\x00") for c in log.split("\x1e")]
    return [(head.split("\x01"), ln.strip(), i) for head, _, msg in parts for ln in msg.splitlines()
            for i in re.findall(r"\[(\d+-\d+)\]", ln)]


def marks() -> dict[str, str]:
    """'Done: <sha>' or 'Skipped (<sha>: <line>)' per change id a commit on origin/main names, newest wins."""
    out: dict[str, str] = {}
    for (sha, *_), ln, i in _named("origin/main"):
        out.setdefault(i, f"Skipped ({sha}: {ln[:200]})" if ln.lower().startswith("skip") else f"Done: {sha}")
    return out


def unshipped(done: dict[str, str]) -> dict[str, str]:
    """'<sha> on <branch>, <age>' per change id only a branch's commit names: being shipped, or forgotten."""
    out: dict[str, str] = {}
    for (sha, ref, age), _, i in _named("--branches", "--not", "origin/main"):
        if i not in done:
            out.setdefault(i, f"{sha} on {ref.removeprefix('refs/heads/')}, {age}")
    return out
