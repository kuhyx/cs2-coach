"""Several finished commits out with one e2e, one coverage and one deploy (2026-12-28, seven ideas on NadeDrill).

    .venv/bin/python tools/shiptrain.py [--deploy] [COMMIT ...]

tools/ship.py ships one commit, and its e2e runs again whenever another ship moved the same plugin: N agents on one
plugin pay for up to N times N e2e runs, and hold the deploy lock for minutes. Here each agent ends with one local
commit, tested on its own; this picks them, in the order given, onto a fresh upstream in this (clean) worktree and
ships them together as they are: every commit keeps its own message ([idea id], tests), the e2e and coverage run
once, at the same time, on the tree that goes live. The rest (locks, rerun after a move, push) is ship.py's.
An empty commit (it only closes an idea) goes along. One that does not apply stops it: resolve, `git cherry-pick
--continue`, run it again with the ones after it. A failed check too: fix it with a commit on top (or drop the
commit), run it again with no COMMIT.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ship
from coach import e2eslot


def pick(commits: list[str], say=print) -> bool:
    """Each commit onto a fresh upstream, in order; False at the first that does not apply (left for a hand)."""
    if commits and not ship.rebase(say):
        return False
    for i, c in enumerate(commits):
        if subprocess.run(["git", "cherry-pick", "--allow-empty", c], cwd=ship.REPO, check=False,
                          stdout=subprocess.DEVNULL).returncode:
            rest = " ".join(commits[i + 1:]) or "no COMMIT"
            say(f"{c} does not apply: {', '.join(ship.git('diff', '--name-only', '--diff-filter=U').split())}. "
                f"Resolve, git cherry-pick --continue, then run again with {rest}")
            return False
    return True


def main(argv: list[str], say=print) -> int:
    deploy, commits = "--deploy" in argv, [a for a in argv if a != "--deploy"]
    if any(c.startswith("-") for c in commits) or ship.git("status", "--porcelain", "--untracked-files=no"):
        say("usage: shiptrain.py [--deploy] [COMMIT ...], in a worktree without changes")
        return 1
    if not pick(commits, say):
        return 1
    ahead, files = ship.unpushed()
    if not ahead:
        say("no commit to ship")
        return 1
    drills = ship.drills_touched(files)
    say(f"{ahead} commits together: {ship.git('log', '--reverse', '--format=%h', '@{u}..HEAD').replace(chr(10), ' ')}; "
        f"e2e: {', '.join(drills) or 'no drill touched'}")
    jobs = ship.jobs("", drills, deploy, commit=False)
    # the commits are made: in the commit's place runs the check its hook runs, beside the e2e
    check = {"commit": cmd for cmd in ship.coverage().values()}
    return 0 if ship.ship(check | jobs, deploy, say) else 1


if __name__ == "__main__":
    sys.exit(e2eslot.refused() or main(sys.argv[1:]))   # no build slot held for its e2e
