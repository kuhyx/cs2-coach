"""Commit and its bot e2e at the same time, then push (kuhy, 2026-12-18: "make them always run at the
same time": one after the other, commit + e2e + push took about 65 s, side by side about 46 s).

    uv run python tools/ship.py -m MESSAGE [--drill trade ...] [--deploy]

Commits what is staged. The drills: --drill, else every server drill whose plugin the staged change
touches (plugins/<plugin>/, coach.serverdrills.DRILLS; plugins/DrillCore/ is all of them; a file another
plugin's .csproj links, as TradeDrill links PeekReplay/FirstStop.cs, is that plugin's too). git commit
(its hook runs tools/coverage.sh) and one tools/peekserver/e2e.py per drill start together, each e2e on
its own test server slot. Once all passed: git pull --rebase, then git push to the branch's upstream
(a worktree branch todo/x that tracks origin/main pushes HEAD:main; a bare push refuses that). Anything
failed: no push (a passed commit stays local, fix and push it). --deploy holds each deployed plugin's lock
(deploy_lock: <git common dir>/ship-locks/<Plugin>.lock, shared by every worktree) from before the e2e until
after the push, and a branch behind its upstream commits and rebases first, the e2e after: so two agents
on one plugin take turns and each deploy is built on the other's pushed change, never over it. Pushed: kuhy's checkout takes it within
seconds (.githooks/reference-transaction starts scripts/sync_main.sh). Its logs: <the worktree's git dir>/ship/
<what>.log, so ships in parallel worktrees never write the same file. Run it in the background
(CLAUDE.md: never block longer than a minute).
"""
from __future__ import annotations

import argparse
import fcntl
import subprocess
import sys
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from coach import serverdrills


def drills_touched(paths: list[str]) -> list[str]:
    """The self-tested drills whose plugin a path is in (DrillCore: all of them)."""
    tested = {d.plugin: k for k, d in serverdrills.DRILLS.items() if d.selftest}
    plugins = {p.split("/")[1] for p in paths if p.startswith("plugins/") and p.count("/") >= 2}
    plugins |= {proj.parent.name for proj in (REPO / "plugins").glob("*/*.csproj") for p in paths
                if p.startswith("plugins/") and f'Include="../{p.removeprefix("plugins/")}"' in proj.read_text()}
    if "DrillCore" in plugins:
        return sorted(tested.values())
    return sorted(tested[p] for p in plugins if p in tested)


def staged() -> list[str]:
    return subprocess.run(["git", "diff", "--cached", "--name-only"], cwd=REPO, capture_output=True, text=True,
                          check=False).stdout.split()


def jobs(message: str, drills: list[str], deploy: bool, empty: bool = False) -> dict[str, list[str]]:
    """name -> command: the commit and each drill's e2e."""
    out = {"commit": ["git", "commit", "-q", "-m", message] + (["--allow-empty"] if empty else [])}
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


def plugins(drills: list[str]) -> list[str]:
    """The plugins these drills' e2e would deploy, sorted (the locks' order: no two ships deadlock)."""
    return sorted({serverdrills.DRILLS[d].plugin for d in drills if d in serverdrills.DRILLS})


@contextmanager
def deploy_lock(plugin: str, say=print) -> Iterator[None]:
    """The plugin's deploy lock, held till the block ends; says so when another ship holds it."""
    d = Path(git("rev-parse", "--path-format=absolute", "--git-common-dir") or "/tmp") / "ship-locks"
    d.mkdir(parents=True, exist_ok=True)
    with open(d / f"{plugin}.lock", "w") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            say(f"waiting: another ship is deploying {plugin}")
            fcntl.flock(f, fcntl.LOCK_EX)
        yield


def behind() -> bool:
    """The upstream has commits this branch lacks (fetched first); False with no upstream."""
    subprocess.run(["git", "fetch", "-q"], cwd=REPO, check=False)
    return subprocess.run(["git", "merge-base", "--is-ancestor", "@{u}", "HEAD"], cwd=REPO, check=False,
                          capture_output=True).returncode == 1


def ship(cmds: dict[str, list[str]], deploy: bool, say=print) -> bool:
    """Commit and e2e at once, then push; a deploy under its plugins' locks, on a branch up to date."""
    if not deploy or len(cmds) == 1:
        return run_all(cmds, say) and push(say)
    with ExitStack() as locks:
        for p in plugins([n.removeprefix("e2e-") for n in cmds if n != "commit"]):
            locks.enter_context(deploy_lock(p, say))
        if behind():
            say("behind the upstream: commit and rebase first, then the e2e on the rebased tree")
            if not (run_all({"commit": cmds["commit"]}, say) and rebase(say)):
                return False
            return run_all({k: v for k, v in cmds.items() if k != "commit"}, say) and push(say)
        return run_all(cmds, say) and push(say)


def rebase(say=print) -> bool:
    ok = subprocess.run(["git", "pull", "--rebase", "-q"], cwd=REPO, check=False).returncode == 0
    if not ok:
        say("git pull --rebase -q failed: not pushed")
    return ok


def push(say=print) -> bool:
    if not rebase(say):
        return False
    if subprocess.run(cmd := push_cmd(), cwd=REPO, check=False).returncode != 0:
        say(f"{' '.join(cmd)} failed: not pushed")
        return False
    say("pushed")
    return True


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("-m", "--message", required=True)
    ap.add_argument("--drill", action="append", default=None, help="an e2e to run (default: the drills touched)")
    ap.add_argument("--deploy", action="store_true", help="e2e.py --deploy: all passed, the plugin goes live")
    ap.add_argument("--empty", action="store_true", help="an empty commit (a 'Skip [id]: why' note): no e2e, "
                    "the hooks skip a tree that is HEAD's")
    a = ap.parse_args(argv)
    if a.empty:
        print("empty commit: no e2e")
        return 0 if ship(jobs(a.message, [], False, empty=True), False) else 1
    files = staged()
    if not files:
        print("nothing staged (an empty commit: --empty)")
        return 1
    drills = a.drill if a.drill is not None else drills_touched(files)
    print("commit + e2e at once:", ", ".join(drills) or "no drill touched, commit only")
    return 0 if ship(jobs(a.message, drills, a.deploy), a.deploy) else 1


if __name__ == "__main__":
    sys.exit(main())
