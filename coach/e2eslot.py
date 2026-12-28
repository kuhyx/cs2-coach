"""A bot e2e holds no build slot (tools/peekserver/e2e.py, nadecal.py, e2e_client.py; tools/ship.py, shiptrain.py).

The board's build lock wraps each `uv run ...` a session types and holds one of the PC's few build slots till it
ends. An e2e is no build, nor is the ship that runs some: it waits for a game server (13 s of CPU in 108 s), and
before that for a free test server (2026-12-28: one held its slot 414 s with all 9 taken), while real builds queue
behind it. The test servers are its own limit (coach.testserver). So `uv run python <script>` under the lock is
refused at once, with the same command to run plainly: the lock leaves a script run by python itself alone, and tools
inside it that build take it themselves. A ship's own e2e runs are python's children, not uv's: they go on as before.
"""
from __future__ import annotations

import os
import shlex
import sys
from pathlib import Path

HELD = "TODOIMPL_BUILD_LOCK_HELD"   # "1" in everything that runs under a build slot (the board's buildlock.sh)


def parent(proc: Path = Path("/proc")) -> str:
    """The name of the process that started this one ("" when it is gone)."""
    try:
        return (proc / str(os.getppid()) / "comm").read_text().strip()
    except OSError:
        return ""


def refused(say=print) -> int:
    """2 (the exit code) when `uv run` started this script in a build slot, the plain command said; else 0."""
    if os.environ.get(HELD) != "1" or parent() != "uv":
        return 0
    say("not run: `uv run` holds a build slot of the PC, and this mostly waits for a game server. Run it plainly:\n  "
        + shlex.join([sys.executable, *sys.orig_argv[1:]]))
    return 2
