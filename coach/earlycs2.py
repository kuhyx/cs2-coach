"""A cold CS2 loads while the drill server boots, not after it.

Review 1798830694: practice opened CS2 only once the server was up, 9-10 s later in each of that day's three
starts (65 server starts on record: median 9.0 s, 5-19 s), dead time before a game that is slow to load.
boot() asks Steam for CS2 first, if none runs, then boots the server. The join link still waits for the server
(launch()) and the session stays "launched", so coach.rejoin's limits and his Abort treat it as before. An
Abort during the boot finds that CS2 through booting() and closes it if it is his click (coach.aborting).
No server: that CS2 sits in its main menu, where the console version cannot be loaded (Linux CS2 opens no
netcon and the menu drops the bound key, so it would wait 45 s for practice's restart): it is closed at once
and started anew.
"""
from __future__ import annotations

import time
from collections.abc import Callable

from coach import aborting, cs2ctl, peekserver
from coach import launch as launcher
from coach.launch import PracticeError, ask_steam  # a name of its own here, so a test can stub it
from coach.paths import ROOT

FILE = ROOT / "data" / "early_cs2"  # when the start in flight asked Steam; a file: an Abort is another process
STALE_S = peekserver.READY_S + aborting.OPENING_S  # one left by a start that died: ignored after this


def cold() -> bool:
    """No CS2 to reuse: the start has to open one."""
    return not cs2ctl.cs2_running()


def boot(t: dict, since: float, minutes: float, **opts: object) -> str | None:
    """peekserver.boot for the server target `t` of a start begun at `since`, a cold CS2 loading beside it
    (then t["asked"], for launch()). None: no server, and the CS2 opened here is closed again."""
    asked = _ask(t["server"], since) if cold() else None
    try:
        sid = peekserver.boot(t["server"], t["map"], minutes, **opts)
    except Exception:
        FILE.unlink(missing_ok=True)  # a failed start: no later Abort's business
        raise
    if asked:
        aborting.check(since)  # aborted: FILE stays for abort(), which closes CS2 if it was his click
        if not sid:
            aborting._close(asked, time.time())  # waits for Steam to bring it up, then closes it
        FILE.unlink(missing_ok=True)
        t["asked"] = True
    return sid


def _ask(drill: str, since: float) -> float:
    asked = time.time()
    FILE.parent.mkdir(exist_ok=True)
    FILE.write_text(repr(asked))  # before the check: an Abort from here on finds it
    try:
        aborting.check(since)
    except PracticeError:
        FILE.unlink(missing_ok=True)  # Steam was never asked
        raise
    ask_steam(drill)
    return asked


def launch(t: dict, otherwise: Callable[[dict], str]) -> str:
    """How CS2 gets onto `t`: one already asked for only needs the join once its window is up."""
    if not t.get("asked"):
        return otherwise(t)
    launcher._join_later(peekserver.connect_url(), t["server"])
    return "launched"


def booting() -> dict | None:
    """For abort(): what coach.aborting.opened and close need of the session of a start still booting its
    server, whose CS2 Steam was asked for. Taken once; None: no such start."""
    try:
        asked = float(FILE.read_text())
    except (OSError, ValueError):
        return None
    FILE.unlink(missing_ok=True)
    return {"how": "launched", "started": asked} if time.time() - asked < STALE_S else None
