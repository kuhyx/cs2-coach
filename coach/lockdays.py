"""What the lock (cs2-guard) still wants for today and the days after it.

kuhy, 2026-12-17, "did I already invest enough time to justify no drills on sunday/saturday
and friday?": the app called Fri-Sun done after 10, 8 and 5 minutes played ahead for them,
while the lock still wanted 16, 130 and 130. A day is done only when the lock owes nothing
for it, so the coach asks the lock itself (`cs2-guard owed`: its quota, the day's own
minutes and its bank run on past today) and never keeps a second copy of its rules.

The guard needs Python 3.14 (this venv is older), so it runs as its own process. Its
answer is kept until the ledger changes, the day turns, or a minute passes (a free or sick
day set meanwhile).
"""
from __future__ import annotations

import json
import subprocess
import time
from datetime import date

from coach import ledger
from coach.paths import ROOT

GUARD = ["/usr/bin/python3", "-m", "cs2_guard", "owed"]
TIMEOUT_S = 10
_CACHE: dict[tuple, list[dict] | None] = {}


def _ask() -> list[dict] | None:
    try:
        run = subprocess.run(GUARD, cwd=ROOT / "guard", capture_output=True, text=True,
                             timeout=TIMEOUT_S, check=True)
        rows = json.loads(run.stdout)
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    if not isinstance(rows, list) or not all(isinstance(r, dict) and "day" in r and "owed" in r for r in rows):
        return None
    return rows


def days() -> list[dict] | None:
    """[{day, asks, minutes, bank, owed, drills_left, ...}] for today and the 6 days after; None: the lock can't say."""
    try:
        stamp = ledger.LEDGER.stat().st_mtime_ns
    except OSError:
        stamp = 0
    key = (stamp, date.today().isoformat(), int(time.monotonic() // 60))
    if key not in _CACHE:
        _CACHE.clear()
        _CACHE[key] = _ask()
    return _CACHE[key]


def paid_today() -> bool:
    """The lock wants nothing more today (False when it can't say)."""
    return (owed() or {}).get(date.today().isoformat()) == 0


def owed() -> dict[str, int] | None:
    """Day (ISO) -> minutes the lock still wants for it; None when it can't say."""
    rows = days()
    return None if rows is None else {r["day"]: int(r["owed"]) for r in rows}


def left() -> dict[str, int] | None:
    """Day (ISO) -> drill minutes the lock still wants from it to its week's Sunday; None when it can't say."""
    rows = days()
    return None if rows is None else {r["day"]: int(r["drills_left"]) for r in rows if "drills_left" in r}
