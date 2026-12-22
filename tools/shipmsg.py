"""tools/ship.py -m with nothing staged but commits not on the upstream yet: they go under the -m message.

Before 2026-12-22 ship.py pushed such commits as they were and ignored -m, so e102c9c reached origin/main as
"wip: strafe e2e speed" (8d023f9, an empty commit, carries its message). Now one commit whose message already
is the -m message ships as it is; anything else (a wip subject, several commits) is squashed: git reset --soft
to the merge base with the upstream, so the very same change is staged and ship.py commits it with -m.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=False)


def norm(message: str) -> str:
    """A message as `git commit -m` keeps it (cleanup "whitespace"): no trailing blanks, outer or doubled blank lines."""
    return re.sub(r"\n{3,}", "\n\n", "\n".join(line.rstrip() for line in message.splitlines()).strip("\n"))


def local_messages(repo: Path) -> list[str] | None:
    """The messages of the commits on HEAD not on its upstream, newest first (None: no upstream)."""
    r = _git(repo, "log", "--format=%B%x00", "@{u}..HEAD")
    return None if r.returncode else [m for m in (norm(s) for s in r.stdout.split("\0")) if m]


def squash(message: str, repo: Path, say=print) -> bool | None:
    """False: the one local commit already has this message, it ships as it is. True: the local commits are
    reset (--soft) onto their merge base with the upstream, their change staged for the -m commit. None: failed."""
    msgs = local_messages(repo)
    if msgs == [norm(message)]:
        return False
    head = _git(repo, "rev-parse", "--short", "HEAD").stdout.strip()
    base = _git(repo, "merge-base", "@{u}", "HEAD").stdout.strip()
    if msgs is None or not base or _git(repo, "reset", "-q", "--soft", base).returncode:
        say("nothing staged: could not squash the commits not on the upstream yet, not shipped")
        return None
    subject = msgs[0].splitlines()[0] if msgs else ""
    say(f"nothing staged: the {len(msgs)} commit(s) not on the upstream yet (HEAD {head} \"{subject[:60]}\") had "
        f"another message than -m: squashed (git reset --soft {base[:9]}) into one commit with the -m message "
        f"(undo: git reset --soft {head})")
    return True
