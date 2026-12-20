"""A change he rated down is reverted at once, from the coach itself (coach.changes; kuhy, 2026-12-20: "negative
one + my negative feedback should be reverted IMMEDIATELY right inside the tutor itself").

queue(sha) starts `python -m coach.changerevert <sha>` in a user unit of its own (as coach.sessionreview.queue),
so the app's request never waits. run(sha): a fresh worktree off origin/main (WORK/<sha12>, branch
revert/<sha12> tracking origin/main), `git revert --no-commit <sha>`, then tools/ship.py --deploy there: it commits
the revert (its hook runs tools/coverage.sh), runs the bot e2e of every drill whose plugin the revert touches,
deploys them and pushes to main. The message names his words; an idea id goes in as plain text, never in square
brackets (coach.ideas.marks reads "[<id>]" as a done idea). The state in data/change_ratings.json: reverting,
then live, or failed with why. A revert that conflicts with later commits, or a ship that fails, becomes an agent
task (coach.plan.add, as coach.reviewask.failed), so the todoImplementer board finishes it by hand.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

from coach import changes
from coach.paths import ROOT

WORK = Path.home() / ".cache" / "cs2-coach" / "revert"
SHIP_S = 3600   # the commit, the e2e and the deploy
GIT_S = 120
TAIL = 600      # characters of a failed ship's output kept as its why


def _env() -> dict[str, str]:
    """No GIT_* of a hook; ~/.local/bin on PATH (flutter, claude: a user unit has /usr/bin only)."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["PATH"] = f"{Path.home() / '.local' / 'bin'}:{env.get('PATH', '/usr/bin')}"
    return env | {"CS2COACH_TEST_SLOTS": env.get("CS2COACH_TEST_SLOTS", "9")}


def _run(cmd: list[str], cwd: Path, timeout: float = GIT_S) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, check=False, timeout=timeout, env=_env())
    except (OSError, subprocess.SubprocessError) as e:
        return subprocess.CompletedProcess(cmd, 1, "", f"{type(e).__name__}: {e}")


def queue(sha: str) -> bool:
    """Start the revert of `sha` in the background; False if it did not start."""
    cmd = ["systemd-run", "--user", f"--unit=cs2-coach-revert-{sha[:12]}", "--collect", "--quiet",
           f"--working-directory={ROOT}", "--property=Nice=19", "uv", "run", "--frozen",
           "python", "-m", "coach.changerevert", sha]
    return _run(cmd, ROOT, timeout=30).returncode == 0


def plain(s: str) -> str:
    """`s` without square brackets (an idea id in them would mark that idea done)."""
    return s.replace("[", "").replace("]", "")


def message(sha: str, row: dict) -> str:
    when = time.strftime("%Y-%m-%d", time.localtime(row.get("t") or time.time()))
    return plain(f'Revert {sha[:12]} "{row.get("title")}" (kuhy\'s thumbs down, {when}: "{row.get("note")}")\n\n'
                 f"This reverts commit {sha}. kuhy rated it down in the app's changes list (coach.changes) and the "
                 "coach reverted it at once (coach.changerevert).")


def _task(sha: str, row: dict, why: str) -> None:
    """The revert as an agent task, when the coach could not ship it."""
    from coach import ideas, plan
    f = WORK / f"{sha[:12]}.plan.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"source": f"kuhy's thumbs down of {sha[:12]}", "drill_changes": [{
        "drill": plan.LANE, "title": plain(f"Revert {sha[:12]} by hand ({row.get('drill')}): {row.get('title')}"),
        "why": plain(f"kuhy rated it down: \"{row.get('note')}\". The coach's own revert failed: {why}"),
        "change": f"git revert {sha} (resolve its conflicts keeping every later change that does not need it), "
                  "test, ship with tools/ship.py --deploy; never re-propose it."}]}))
    try:
        plan.add(f)
        ideas.ensure()
    except (OSError, ValueError):
        return


def _fail(sha: str, row: dict, why: str) -> str:
    changes.mark(sha, state="failed", why=why)
    _task(sha, row, why)
    return "failed"


def run(sha: str) -> str:
    """Revert `sha` and ship it: "live", or "failed" (its why in the rating, an agent task made)."""
    row = changes.ratings().get(sha)
    if not row or row.get("rating") != "down":
        return "not rated down"
    changes.mark(sha, state="reverting", why="")
    d = WORK / sha[:12]
    _run(["git", "fetch", "-q", "origin"], ROOT)
    if d.exists():
        _run(["git", "worktree", "remove", "--force", str(d)], ROOT)
    add = _run(["git", "worktree", "add", "-q", "-B", f"revert/{sha[:12]}", str(d), "origin/main"], ROOT)
    if add.returncode != 0:
        return _fail(sha, row, f"no worktree: {add.stderr.strip()[-TAIL:]}")
    try:
        _run(["git", "branch", "-q", "--set-upstream-to=origin/main"], d)
        if _run(["git", "revert", "--no-commit", sha], d).returncode != 0:
            _run(["git", "revert", "--abort"], d)
            return _fail(sha, row, "later changes build on it: it needs a hand (an agent task is queued)")
        if _run(["git", "diff", "--cached", "--quiet"], d).returncode == 0:  # undone already (7d31048 was, by hand)
            changes.mark(sha, state="live", why="it was undone already")
            return "live"
        ship = _run(["uv", "run", "python", "tools/ship.py", "-m", message(sha, row), "--deploy"], d, timeout=SHIP_S)
        if ship.returncode != 0:
            return _fail(sha, row, "the ship failed: " + (ship.stdout + ship.stderr).strip()[-TAIL:])
        changes.mark(sha, state="live", why="")
        return "live"
    finally:
        _run(["git", "worktree", "remove", "--force", str(d)], ROOT)
        _run(["git", "branch", "-q", "-D", f"revert/{sha[:12]}"], ROOT)


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    if len(args) != 1:
        print("usage: python -m coach.changerevert SHA", file=sys.stderr)
        return 2
    print(out := run(args[0]))
    return 0 if out == "live" else 1


if __name__ == "__main__":
    raise SystemExit(main())
