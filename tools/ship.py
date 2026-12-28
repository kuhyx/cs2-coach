"""Commit and its bot e2e at the same time, then push (kuhy, 2026-12-18: "make them always run at the
same time").

    .venv/bin/python tools/ship.py -m MESSAGE [--drill trade ...] [--deploy]

Commits what is staged. The drills: --drill, else every server drill whose plugin the staged change or a
local commit not on the upstream yet touches (both go out with the push) (plugins/<plugin>/,
coach.serverdrills.DRILLS; plugins/DrillCore/ is all of them; a file another plugin's .csproj links, as
TradeDrill links PeekReplay/FirstStop.cs, is that plugin's too) and every one whose coach side imports a
changed coach/ module (tools/shipmap.py). git commit
(its hook runs tools/coverage.sh) and one tools/peekserver/e2e.py per drill start together, each e2e on
its own test server slot. Once all passed: git pull --rebase, then git push to the branch's upstream
(a worktree branch tracking origin/main pushes HEAD:main). Anything
failed: no push (a passed commit stays local, fix and push it).
--deploy runs the commit and the e2e (without its --deploy) unlocked, then the rebase and tools/coverage.sh on
the rebased tree (so the push's hook skips it), then takes each deployed plugin's lock (deploy_lock: <git
common dir>/ship-locks/<Plugin>.lock, shared by every worktree) and fetches. An upstream that changed none of
these plugins since the e2e's base (moved()): the very DLL the e2e passed goes live (install.sh --plugin,
CS2COACH_TESTED_IN: the e2e's slot), then the push. One that changed some: locks let go, rebase, only those
drills' e2e (and coverage) again unlocked, then locks and fetch again. Moved once more (UNLOCKED_RERUNS): that
rerun is under all the locks, with --deploy, so no ship is overtaken for ever. Two agents on one plugin take
turns only for the deploy, and each deploy is built on the other's pushed change, never over it.
Nothing staged but commits not on the upstream yet (a commit made by hand): one whose message is the -m message
ships as it is, no new commit, the e2e for the plugins it touches; else they are squashed into one commit with
the -m message (tools/shipmsg.py), then shipped as a staged change.
Pushed: kuhy's checkout takes it within seconds (.githooks/reference-transaction starts scripts/sync_main.sh). Its logs: <the worktree's git dir>/ship/
<what>.log, so ships in parallel worktrees never write the same file. Run it in the background
(CLAUDE.md: never block longer than a minute).
"""
from __future__ import annotations

import argparse
import fcntl
import re
import subprocess
import sys
import time
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tools"))

import shipmap
import shipmsg
from coach import e2eslot, serverdrills, testserver

BUILD = ["nice", "-n", "19", "ionice", "-c", "3"]  # a deploy's rebuild yields to his running CS2 (e2e.py's)
UNLOCKED_RERUNS = 1  # e2e reruns without the locks after the upstream changed a plugin, before one under them


def drills_touched(paths: list[str]) -> list[str]:
    """The self-tested drills whose plugin a path is in, or whose coach side imports a changed coach module."""
    return sorted(set(plugin_drills(paths)) | set(shipmap.coach_drills(paths, serverdrills.DRILLS)))


def plugin_drills(paths: list[str]) -> list[str]:
    """The self-tested drills whose plugin a path is in (DrillCore: all of them). Spray too, off the plan:
    its e2e plays SprayDrill on its server again since 5e9e46a (e2e_checks.OFF_PLAN)."""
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


def jobs(message: str, drills: list[str], deploy: bool, empty: bool = False, commit: bool = True) -> dict[str, list[str]]:
    """name -> command: the commit (not with `commit` False: made) and each drill's e2e (this run's own venv)."""
    out = {"commit": ["git", "commit", "-q", "-m", message] + (["--allow-empty"] if empty else [])} if commit else {}
    for d in drills:
        out[f"e2e-{d}"] = [sys.executable, "tools/peekserver/e2e.py", "--drill", d] + (["--deploy"] if deploy else [])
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


def run_all(cmds: dict[str, list[str]], say=print, retry: str = "e2e-") -> bool:
    """All at once; True when every one exited 0. Each one's output in logdir()/<name>.log. A failed one whose
    name starts with `retry` (an e2e: a bot's timing check flakes on a loaded machine) runs once more, all such
    together, the first run's log kept as <name>.first.log; the second run's result stands."""
    logs = logdir()
    failed = _run(cmds, logs, say)
    again = {n: cmds[n] for n in failed if n.startswith(retry)}
    for n in again:
        (logs / f"{n}.log").replace(logs / f"{n}.first.log")
    if again:
        say(f"rerun once: {', '.join(again)}")
        failed = [n for n in failed if n not in again] + _run(again, logs, say)
    return not failed


def _run(cmds: dict[str, list[str]], logs: Path, say) -> list[str]:
    """Start all, wait for all; the names that exited non-zero."""
    procs, failed = {}, []
    for name, cmd in cmds.items():
        log = open(logs / f"{name}.log", "w")  # noqa: SIM115 - closed below
        procs[name] = (subprocess.Popen(cmd, cwd=REPO, stdout=log, stderr=subprocess.STDOUT), log)
    for name, (p, log) in procs.items():
        code = p.wait()
        log.close()
        say(f"{name}: {'passed' if code == 0 else f'FAILED ({code}), see {logs / name}.log'}")
        if code:
            failed.append(name)
    return failed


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


def unpushed() -> tuple[int, list[str]]:
    """The commits on HEAD not on its upstream yet, and the files they change ((0, []) without an upstream)."""
    return int(git("rev-list", "--count", "@{u}..HEAD") or 0), git("diff", "--name-only", "@{u}...HEAD").split()


def moved(drills: list[str], tested: str) -> list[str]:
    """The plugins of these drills the upstream changed since `tested`'s base (fetched first): their build is
    not the one the e2e passed, so it must run again."""
    subprocess.run(["git", "fetch", "-q"], cwd=REPO, check=False)
    return sorted(set(plugins(plugin_drills(git("diff", "--name-only", f"{tested}...@{{u}}").split()))) & set(plugins(drills)))


def coverage() -> dict[str, list[str]]:
    """tools/coverage.sh as a job, none when HEAD's tree passed it (the hooks' record): the push's hook skips it."""
    f = Path(git("rev-parse", "--path-format=absolute", "--git-path", "coverage-passed") or "/nonexistent")
    tree = git("rev-parse", "HEAD^{tree}")
    return {} if tree and f.exists() and tree in f.read_text().split() else {"coverage": [str(REPO / "tools" / "coverage.sh")]}


def slot_of(drill: str) -> testserver.Slot:
    """The test server its e2e ran on, from its log's "test server N: ..." (slot 0 if none)."""
    log = logdir() / f"e2e-{drill}.log"
    m = re.search(r"^test server (\d+): ", log.read_text(errors="replace") if log.exists() else "", re.M)
    return testserver.Slot(int(m[1]) if m else 0)


def deploy_tested(drills: list[str], say=print) -> bool:
    """Each drill's plugin to the live server, the DLL its e2e passed (install.sh reuses the slot's build while its
    stamp is these sources, else builds these same sources): as e2e.py --deploy does."""
    for p, d in {serverdrills.DRILLS[d].plugin: d for d in reversed(drills)}.items():
        if not testserver.build(BUILD, p, live=True, slot=slot_of(d)):
            say(f"deploy failed: the live server keeps its {p}, not pushed")
            return False
        say(f"deployed: the live server has this {p}, the build e2e-{d} passed")
    return True


def ship(cmds: dict[str, list[str]], deploy: bool, say=print) -> bool:
    """Commit and e2e at once, then push; with a deploy, deploy and push under the plugins' locks (module doc)."""
    e2e = {k: v for k, v in cmds.items() if k != "commit"}
    if not deploy or not e2e:
        return run_all(cmds, say) and push(say)
    drills = [n.removeprefix("e2e-") for n in e2e]
    if not run_all({k: [a for a in v if a != "--deploy"] if k in e2e else v for k, v in cmds.items()}, say):
        return False
    tested = dict.fromkeys(drills, git("rev-parse", "HEAD"))  # drill -> the commit its e2e passed
    if not (rebase(say) and run_all(coverage(), say)):  # the push's rebase and its hook's coverage, unlocked too
        return False
    for left in range(UNLOCKED_RERUNS, -1, -1):
        with ExitStack() as locks:
            for p in plugins(drills):
                locks.enter_context(deploy_lock(p, say))
            t = time.monotonic()
            try:
                changed = sorted({p for base in dict.fromkeys(tested.values())
                                  for p in moved([d for d in drills if tested[d] == base], base)})
                if not changed:
                    return deploy_tested(drills, say) and push(say)
                again = [d for d in drills if serverdrills.DRILLS[d].plugin in changed]
                kept = [d for d in drills if d not in again]
                say(f"the upstream changed {', '.join(changed)} since the e2e's base: rebase, then "
                    f"{'unlocked' if left else 'under the lock'} the e2e again of {', '.join(again)} only"
                    + (f", {', '.join(kept)} from their tested build" if kept else ""))
                if not left:
                    return (rebase(say) and run_all({f"e2e-{d}": e2e[f"e2e-{d}"] for d in again} | coverage(), say)
                            and deploy_tested(kept, say) and push(say))
            finally:
                say(f"deploy lock held {time.monotonic() - t:.0f} s")
        if not rebase(say):  # the locks are free for the other ships while these run
            return False
        tested |= dict.fromkeys(again, git("rev-parse", "HEAD"))
        if not run_all({f"e2e-{d}": [a for a in e2e[f"e2e-{d}"] if a != "--deploy"] for d in again} | coverage(), say):
            return False


def rebase(say=print) -> bool:
    ok = subprocess.run(["git", "pull", "--rebase", "-q"], cwd=REPO, check=False).returncode == 0
    if not ok:
        say("git pull --rebase -q failed: not pushed")
    return ok


PUSH_TRIES = 4  # a push that lost the race to another lane's (main moved, "cannot lock ref"): rebase, push again


def push(say=print) -> bool:
    """Rebase, push; a refused push rebases and pushes again, not a whole new ship (its commit and e2e passed)."""
    for k in range(1, PUSH_TRIES + 1):
        if not rebase(say):
            return False
        if subprocess.run(cmd := push_cmd(), cwd=REPO, check=False).returncode == 0:
            say("pushed")
            return True
        say(f"{' '.join(cmd)} failed: " + ("not pushed" if k == PUSH_TRIES else f"rebase and push again ({k + 1}/{PUSH_TRIES})"))
    return False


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
    files, empty = staged(), False
    ahead, local = unpushed()  # its commits go out with the push too: their drills' e2e too (a staged change or not)
    ahead, files = (0 if files else ahead), sorted(set(files) | set(local))
    if ahead and (squashed := shipmsg.squash(a.message, REPO)) is None:
        return 1
    if ahead and squashed:
        ahead, empty = 0, not files  # their change is staged now: the -m commit (empty for an empty one)
    elif ahead:
        print(f"nothing staged: the {ahead} commit(s) not on the upstream yet (with this -m message) go as they are, no new commit")
    elif not files:
        print("nothing staged and no commit to push (an empty commit: --empty)")
        return 1
    drills = a.drill if a.drill is not None else drills_touched(files)
    print("e2e:" if ahead else "commit + e2e at once:", ", ".join(drills) or ("no drill touched" if ahead else "no drill touched, commit only"))
    return 0 if ship(jobs(a.message, drills, a.deploy, empty=empty, commit=not ahead), a.deploy) else 1

if __name__ == "__main__":
    sys.exit(e2eslot.refused() or main())
