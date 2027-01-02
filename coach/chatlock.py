"""One reply per chat line, across processes (idea 1797684756-1, review 1797684756: "why is there 8 of you ...
there should be exactly one claude session", 9 rows of one line, 9 different answers).

Each chat line, keyed (session, t, text), has a lock file in data/chat_locks/. A watcher takes it with
flock(LOCK_EX | LOCK_NB) before it asks Claude: a second watcher (or a thread) that finds it taken skips the
line, and one that gets it after the first finished sees the reply in the log and skips too. The lock is the
open file, so it goes when the process does (killed mid-answer: the next watcher takes the line over, no
stale lock) and a lock never blocks any other line.
"""
from __future__ import annotations

import fcntl
import hashlib
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

KEEP_S = 86400   # lock files older than this are removed


def name(m: dict) -> str:
    return hashlib.sha1(f"{m.get('session')}|{m.get('t')}|{m.get('text')}".encode()).hexdigest()[:20] + ".lock"  # nosemgrep: insecure-hash-algorithm-sha1 -- a content id or cache key, not security


def prune(folder: Path, now: float) -> None:
    for f in folder.glob("*.lock"):
        try:
            if now - f.stat().st_mtime > KEEP_S:
                f.unlink()
        except OSError:
            pass


@contextmanager
def locked(folder: Path, m: dict, now: float | None = None) -> Iterator[bool]:
    """True while this process alone may answer line `m`; False when another holds it."""
    folder.mkdir(parents=True, exist_ok=True)
    prune(folder, time.time() if now is None else now)
    with (folder / name(m)).open("a") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            yield False
            return
        try:
            yield True
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)
