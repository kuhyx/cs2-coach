"""The e2e's hot reload mid-session (tools/peekserver/e2e.py; --deploy while he plays, kuhy 2026-12-17: "it
all works seamlessly"): once, right after the first rep and once the plugin kept its tally, the plugin's DLL is
rewritten (CounterStrikeSharp reloads it); then a["kept"]: the new plugin took back the state the old one left
and runs with it, read from its took.json (DrillCore Keep.cs: written by its first keep after the load).

Until 2026-12-22 a["kept"] compared state.json before the rewrite with its first write after it: the old
plugin still runs a moment after the rewrite (flow judges a stop each second) and its rep's state could land
then, so a correct reload read LOST, while a reload that judged that rep twice read kept.
"""
from __future__ import annotations

import json
import time

from coach import serverdrills

# a HUD keep after the rep's row (twice a second): the row's own keep (Drill.Row) is from before a drill that
# tallies after its row (strafe: Row, then _tally.Record) took the rep in, so the rewrite waits for the next one.
# Not on state.json's time: Keep writes it only when the state changed, so after a rep that changed nothing
# (spray's "released") it stayed older than the last row and the rewrite came only after the session ended
# (the spray e2e of 2026-12-22 18:50: no verdict). Its session is this one's: the plugin kept its tally.
KEEP_S = 0.6


def _json(drill: str, name: str) -> dict | None:
    """The drill's `name` file (Keep.cs), or None while missing or half written."""
    try:
        return json.loads((serverdrills.folder(drill) / name).read_text())
    except (OSError, ValueError):
        return None


def hot_reload(drill: str, a: dict, rows: list[dict], pending: float | None, say=print) -> float | None:
    """Once, right after the first rep (its marks still up) and once the plugin kept its tally:
    rewrite the plugin's DLL; returns its time, then a["kept"] once the new plugin wrote took.json."""
    if "kept" in a:
        return pending
    folder = serverdrills.folder(drill)
    if pending is None:
        reps = [r["t"] for r in rows if "result" in r]
        if not reps or time.time() < reps[-1] + KEEP_S \
                or (_json(drill, "state.json") or {}).get("session") != a.get("server"):
            return None
        p = serverdrills.DRILLS[drill].plugin
        dll = serverdrills.server_root() / "game/csgo/addons/counterstrikesharp/plugins" / p / f"{p}.dll"
        t = time.time()
        dll.write_bytes(dll.read_bytes())
        say("hot reload: the plugin's DLL rewritten mid-session")
        return t
    f = folder / "took.json"
    if f.exists() and f.stat().st_mtime > pending and (took := _json(drill, "took.json")) is not None:
        a["kept"] = took.get("took") is not None and took.get("took") == took.get("state")
        say(f"hot reload: {'kept' if a['kept'] else 'LOST'} his spot and counts")
    return pending


# after the session ended: the new plugin's took.json may land with the session's last rep (its row's keep),
# which ends the play loop before it reads it (the spray e2e: one rep after the rewrite, then complete)
SETTLE_S = 2.0


def settle(drill: str, a: dict, rows: list[dict], pending: float, say=print, wait_s: float = SETTLE_S) -> None:
    """Once the play loop ended with the DLL rewritten and no verdict yet: a["kept"] from a took.json written
    after the rewrite, read for up to `wait_s` s (none: no verdict, the check fails)."""
    end = time.time() + wait_s
    while "kept" not in a:
        hot_reload(drill, a, rows, pending, say)
        if "kept" in a or time.time() >= end:
            return
        time.sleep(0.25)
