"""The spray ladder's start, read from the sprays he already did, never asked.

kuhy, 2026-12-30, on the app's "Rung" question at a spray session's start: "it should NOT display, this is data
that could be recovered from the game data". No pointer was ever saved (coach.rmgun.PTR), so the app asked for one.
Each past session on Recoil Master has its windows and guns in data/history.jsonl; with the map's lines in CS2's log
and the input log every spray has its gun and bullet time again (coach.rmladder.rows; of his 832 on 2026-12-20 all
but 2). A gun starts at the first rung of the highest bullet time it has CLEAN clean sprays at: the slower ones are
behind him. The step within a bullet time (mode, dot, impacts) is not in any log, so none of it is assumed.
"""
from __future__ import annotations

from collections import Counter
from functools import lru_cache

from coach import history
from coach import rmladder as R
from coach.inputs import input_events

CLEAN = 3  # clean sprays at a bullet time: fewer can be one misread hold


def start(d: dict) -> dict[str, int] | None:
    """Gun -> rungs cleared, from his past sprays (None: none found)."""
    try:
        stamp = history.HISTORY.stat().st_mtime_ns
    except OSError:
        return None
    return _start(str(d.get("id")), stamp)


@lru_cache(maxsize=1)  # the app polls: read again only once another session has ended
def _start(drill: str, _stamp: int) -> dict[str, int] | None:
    rs = [r for s in history.load() if s.get("drill") == drill and s.get("map") == "recoil_master" for r in _rows(s)]
    return pointers(rs) if any(r["gun"] and r["bt"] for r in rs) else None  # inputs gone: not rung 0


def _rows(s: dict) -> list[dict]:
    from coach import practice
    ev = s.get("evidence") or {}
    wins = [(a, b) for a, b in ev.get("wins") or []]
    if not wins:
        return []
    lo, hi = min(a for a, _ in wins), max(b for _, b in wins)
    lines = R.says(R.log_files(lo - 60), wins)
    if not lines:
        return []
    clicks = [e for e in input_events(practice._input_logs(lo - 60), lo - 60, hi + 5) if e[1] in ("b+", "b-")]
    return R.rows(lines, R.holds(clicks), ev.get("guns_t") or [])


def pointers(rs: list[dict]) -> dict[str, int]:
    """Gun -> the rungs below the highest bullet time with CLEAN clean sprays."""
    n = Counter((r["gun"], r["bt"]) for r in rs if r["clean"])
    return {g: max((i for i, bt in enumerate(R.BTS) if n[g, bt] >= CLEAN), default=0) * len(R.STEPS) for g, _ in R.GUNS}
