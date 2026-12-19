"""Which cs2 processes are kuhy's: `pgrep -x cs2` minus the POV clip recorder's own headless CS2
(coach.clipcs2), whose command line carries CLIP_MARK (`+exec cs2coachclip`).

cs2ctl (launch, practice, automatch's demo check), inputrec and matchfetch all ask here, so the clip
instance never looks like him playing: on 2026-12-19 the first test instance opened two match
sessions through GSI and inputrec logged his desktop while it ran. shield/cs2_shield.py keeps its own
copy of the mark (root, stdlib only, installed out of the checkout)."""
from __future__ import annotations

import subprocess
from pathlib import Path

CLIP_MARK = "cs2coachclip"
PROC = Path("/proc")


def _pgrep() -> list[str]:
    return subprocess.run(["pgrep", "-x", "cs2"], check=False, capture_output=True, text=True).stdout.split()


def _cmdline(pid: str) -> bytes:
    try:
        return (PROC / pid / "cmdline").read_bytes()
    except OSError:
        return b""


def split() -> tuple[list[str], list[str]]:
    """(his cs2 pids, the clip recorder's), from one pgrep. A pid with no command line is a process
    that just died (a SIGKILLed clip CS2 lingers a moment as a zombie): neither."""
    cmds = {p: _cmdline(p) for p in _pgrep()}
    cmds = {p: c for p, c in cmds.items() if c}
    mark = CLIP_MARK.encode()
    return [p for p, c in cmds.items() if mark not in c], [p for p, c in cmds.items() if mark in c]


def his() -> list[str]:
    return split()[0]


def clip() -> list[str]:
    return split()[1]
