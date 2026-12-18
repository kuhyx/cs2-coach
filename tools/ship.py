"""Commit and its bot e2e at the same time, then push (kuhy, 2026-12-18: "make them always run at the
same time": one after the other, commit + e2e + push took about 65 s, side by side about 46 s).

    uv run python tools/ship.py -m MESSAGE [--drill trade ...] [--deploy]

Commits what is staged. The drills: --drill, else every server drill whose plugin the staged change
touches (plugins/<plugin>/, coach.serverdrills.DRILLS; plugins/DrillCore/ is all of them). git commit
(its hook runs tools/coverage.sh) and one tools/peekserver/e2e.py per drill start together, each e2e on
its own test server slot. Once all passed: git pull --rebase, then git push to the branch's upstream
(a worktree branch todo/x that tracks origin/main pushes HEAD:main; a bare push refuses that). Anything
failed: no push (a passed commit stays local, fix and push it). Pushed: it starts cs2-coach-sync.service
at once (scripts/sync_main.sh), so kuhy's checkout takes the push and installs it within seconds; there is no
timer (kuhy, 2026-12-18: "either there is a new feature and we act on it, or there is nothing and we do
nothing"). Its logs: <the worktree's git dir>/ship/
<what>.log, so ships in parallel worktrees never write the same file. Run it in the background
(CLAUDE.md: never block longer than a minute).
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from coach import serverdrills


def drills_touched(paths: list[str]) -> list[str]:
    """The self-tested drills whose plugin a path is in (DrillCore: all of them)."""
    tested = {d.plugin: k for k, d in serverdrills.DRILLS.items() if d.selftest}
    plugins = {p.split("/")[1] for p in paths if p.startswith("plugins/") and p.count("/") >= 2}
    if "DrillCore" in plugins:
        return sorted(tested.values())
    return sorted(tested[p] for p in plugins if p in tested)


def staged() -> list[str]:
    return subprocess.run(["git", "diff", "--cached", "--name-only"], cwd=REPO, capture_output=True, text=True,
                          check=False).stdout.split()


def jobs(message: str, drills: list[str], deploy: bool) -> dict[str, list[str]]:
    """name -> command: the commit and each drill's e2e."""
    out = {"commit": ["git", "commit", "-q", "-m", message]}
    for d in drills:
        out[f"e2e-{d}"] = ["uv", "run", "python", "tools/peekserver/e2e.py", "--drill", d] + (["--deploy"] if deploy else [])
    return out


def git(*args: str) -> str:
    """A git query's output, "" when it failed."""
    r = subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True, check=False)
    return r.stdout.strip() if r.returncode == 0 else ""


def logdir() -> Path:
    """This worktree's own log folder (its git dir is its own), so parallel ships never share a log."""
    d = Path(git("rev-parse", "--absolute-git-dir") or "/tmp") / "ship"
    d.mkdir(parents=True, exist_ok=True)
    return d


def push_cmd() -> list[str]:
    """git push to the upstream: remote HEAD:branch (todo/x tracking origin/main -> origin HEAD:main)."""
    up = git("rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}")
    if "/" not in up:
        return ["git", "push", "-q"]
    remote, branch = up.split("/", 1)
    return ["git", "push", "-q", remote, f"HEAD:{branch}"]


def run_all(cmds: dict[str, list[str]], say=print) -> bool:
    """All at once; True when every one exited 0. Each one's output in logdir()/<name>.log."""
    procs, logs = {}, logdir()
    for name, cmd in cmds.items():
        log = open(logs / f"{name}.log", "w")  # noqa: SIM115 - closed below
        procs[name] = (subprocess.Popen(cmd, cwd=REPO, stdout=log, stderr=subprocess.STDOUT), log)
    ok = True
    for name, (p, log) in procs.items():
        code = p.wait()
        log.close()
        say(f"{name}: {'passed' if code == 0 else f'FAILED ({code}), see {logs / name}.log'}")
        ok = ok and code == 0
    return ok


def push(say=print) -> bool:
    for cmd in (["git", "pull", "--rebase", "-q"], None):
        cmd = cmd or push_cmd()
        if subprocess.run(cmd, cwd=REPO, check=False).returncode != 0:
            say(f"{' '.join(cmd)} failed: not pushed")
            return False
    say("pushed")
    live(say)
    return True


SYNC = ["systemctl", "--user", "start", "--no-block", "cs2-coach-sync.service"]


def live(say=print) -> None:
    """kuhy's checkout takes what was just pushed now (scripts/sync_main.sh: a fast-forward, then run.sh
    --no-open). No wait: the unit runs on its own. Without the unit (another machine, CI): nothing."""
    r = subprocess.run(SYNC, cwd=REPO, capture_output=True, text=True, check=False)
    say("live: kuhy's checkout is taking it now" if r.returncode == 0 else f"no sync: {(r.stderr or '').strip()}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("-m", "--message", required=True)
    ap.add_argument("--drill", action="append", default=None, help="an e2e to run (default: the drills touched)")
    ap.add_argument("--deploy", action="store_true", help="e2e.py --deploy: all passed, the plugin goes live")
    a = ap.parse_args(argv)
    files = staged()
    if not files:
        print("nothing staged")
        return 1
    drills = a.drill if a.drill is not None else drills_touched(files)
    print("commit + e2e at once:", ", ".join(drills) or "no drill touched, commit only")
    return 0 if run_all(jobs(a.message, drills, a.deploy)) and push() else 1


if __name__ == "__main__":
    sys.exit(main())
