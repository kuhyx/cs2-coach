"""Rule deathmatch, live: his session's running moving share and a sound on each moving first
shot (review 1797522104: 40.9 % of his first shots on the move three sessions in a row, and the
strip only spoke once his last 15 were over 15 %, coach.dmwarn, so he never saw the session's
number while he played).

From his RUN_N-th first shot under "tap" the lock's strip says "Moving first shots N % (≤ 15)",
N over the whole session so far (rules["moving_pct"], coach.dmdrill.judge), and adds ": stop
before you click" while N is over WARN_PCT (unless the strip names his fault already, coach.dmfault).
On the map it gives way to the map's own target line with its "now" (coach.dmstep, coach.dmhint).
Each moving first shot rings a short bell. The strip over CS2 plays it at the click (click(), called by
tools/dmstrip.py heard()): from the poll it came seconds later, often after his next first shot, and so
blamed a good one (review 1798462069). A click it does not name moving is silent, so the bell and the red
line never disagree: none while he is dead, on the scoreboard, in the menu or out of CS2.
With no strip (nobody holds data/dmstrip.lock, coach.dmwatch.held) the poll rings as before: when his
moving first shots grew (rules["moving_n"]), one bell a poll. Each poll is a process of its own (the app's
gui another), so the count heard lives in data/dmrun.json, keyed by the session's start: the first poll to
see a new one plays it. While a strip runs a poll only notes the count, and so it does for QUIET_S after
the strip went: its last clicks reach the key log up to 5 s later (coach.inputrec) and it rang for them,
so one shot never rings twice.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from coach import dmwarn, dmwatch
from coach.paths import ROOT

RUN_N = 10                    # his first shots before the running share shows
STATE = ROOT / "data" / "dmrun.json"
QUIET_S = 15.0                # from the first poll with the strip gone: a flush of the key log and two polls
SHOT = Path("/usr/share/sounds/freedesktop/stereo/bell.oga")  # 0.14 s, not dmwarn's warning


def running(rules: dict) -> str | None:
    """The session's moving share for the strip, None: not under "tap" or under RUN_N first shots."""
    if "moving_n" not in rules or (rules.get("first_shots") or 0) < RUN_N or rules.get("moving_pct") is None:
        return None
    mv = rules["moving_pct"]
    return f"Moving: {mv:.0f} % (≤ {dmwarn.WARN_PCT:.0f})"


def click(live, started: float | None) -> None:
    """The strip named a first shot (`live`: coach.dmlast.Live): the bell at once when it was moving. As in
    the poll, none under "hs" and none once the session is scored (the strip's `started` is None then)."""
    if started and live.rule == "tap" and live.last["last"]["class"] == "moving":
        dmwarn._play(SHOT)


def bell(started: float, moving_n: int | None) -> None:
    """The poll's bell, with no strip to ring it: his moving first shots grew since the last poll."""
    if moving_n is None:
        return
    try:
        s = json.loads(STATE.read_text())
    except (OSError, json.JSONDecodeError):
        s = {}
    s = s if isinstance(s, dict) and s.get("started") == started else {}
    now, strip = time.time(), s.get("strip")  # True while one runs, then when a poll first saw it gone
    if dmwatch.held():
        strip = True
    elif strip is True:
        strip = now
    if s == (new := {"started": started, "moving": moving_n, "strip": strip}):
        return  # nothing new: no write on every poll
    if moving_n > int(s.get("moving") or 0) and not (strip is True or strip and now - strip < QUIET_S):
        dmwarn._play(SHOT)
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(new))
