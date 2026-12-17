"""Every practice session, however it ended, in data/history.jsonl (kuhy: all training is
recorded and reviewed). The tracker keeps only verified, scored sessions; a dropped, stale or
unverified one left no trace before. One line per session end:

  {"drill", "date", "started", "ended", "why", "map", "server", "minutes",
   "evidence": {...}, "rows": [the plugin's rep lines, server drills only]}

"rules": the official deathmatch's rule report (coach.dmdrill.judge).
why: "logged" (scored into the tracker), "match", "dropped" (abort: the player, the lock or
the GUI), "no_queue" (a DM dropped in the menu, never queued), "stale" (past MAX_SESSION). coach.review reads it.
"""
from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable
from pathlib import Path

from coach import serverdrills
from coach.paths import ROOT

HISTORY = ROOT / "data" / "history.jsonl"
KEEP = ("elapsed_s", "on_map_min", "active_min", "need_min", "shots", "need_shots", "kills", "hs",
        "seen_map", "ok_time", "ok_shots", "verified", "score", "log_lines", "rules", "wins")
log = logging.getLogger(__name__)


def record(active: Path, why: str, evidence: Callable[[dict], dict]) -> dict | None:
    """Append the session in `active` (if any) with how it ended; the line written (None: no
    session). Never raises: a session end must not fail because its record could not be written."""
    try:
        a = json.loads(active.read_text())
    except (OSError, json.JSONDecodeError):
        return None
    try:
        ev = a.get("evidence") if a.get("stage") == "score" else evidence(a)
    except Exception:  # noqa: BLE001  (a broken evidence still gets the session recorded)
        log.exception("history: no evidence for %s", a.get("drill"))
        ev = None
    sid, drill = a.get("server"), a.get("drill")
    if why == "dropped" and drill == "dm" and ev and ev.get("seen_map") is False:
        why = "no_queue"  # ended in the menu: never queued (not: left a game)
    row = {"drill": drill, "date": a.get("date"), "started": a.get("started"), "ended": round(time.time(), 1),
           "why": why, "map": a.get("map") or a.get("mode"), "server": sid, "minutes": a.get("minutes"),
           "evidence": {k: ev[k] for k in KEEP if k in ev} if ev else None,
           "rows": serverdrills.rows(drill, sid) if sid and serverdrills.get(drill) else []}
    try:
        HISTORY.parent.mkdir(parents=True, exist_ok=True)
        with HISTORY.open("a") as f:
            f.write(json.dumps(row, separators=(",", ":")) + "\n")
    except OSError:
        log.exception("history: cannot write %s", HISTORY)
    return row


def load(path: Path | None = None) -> list[dict]:
    """Every recorded session, oldest first (bad lines skipped)."""
    try:
        text = (path or HISTORY).read_text()
    except OSError:
        return []
    out = []
    for ln in text.splitlines():
        try:
            r = json.loads(ln)
        except json.JSONDecodeError:
            continue
        if isinstance(r, dict):
            out.append(r)
    return out
