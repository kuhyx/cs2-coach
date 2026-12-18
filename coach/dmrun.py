"""Rule deathmatch, live: his session's running moving share and a sound on each moving first
shot (review 1797522104: 40.9 % of his first shots on the move three sessions in a row, and the
strip only spoke once his last 15 were over 15 %, coach.dmwarn, so he never saw the session's
number while he played).

From his RUN_N-th first shot under "tap" the lock's strip says "Moving first shots N % (≤ 15)",
N over the whole session so far (rules["moving_pct"], coach.dmdrill.judge), and adds ": stop
before you click" while N is over WARN_PCT (unless the strip names his fault already, coach.dmfault).
On the map it gives way to the map's own target line with its "now" (coach.dmstep, coach.dmhint).
Each time his moving first shots grew (rules["moving_n"]) a short bell plays: the lock asks
`coach.practice --live` every 5 s, so it comes within about 5 s of the shot, one bell a poll.
Each call is a process of its own (the app's gui another), so the count heard lives in
data/dmrun.json, keyed by the session's start: the first poll to see a new one plays it.
"""
from __future__ import annotations

import json
from pathlib import Path

from coach import dmwarn
from coach.paths import ROOT

RUN_N = 10                    # his first shots before the running share shows
STATE = ROOT / "data" / "dmrun.json"
SHOT = Path("/usr/share/sounds/freedesktop/stereo/bell.oga")  # 0.14 s, not dmwarn's warning


def running(rules: dict) -> str | None:
    """The session's moving share for the strip, None: not under "tap" or under RUN_N first shots."""
    if "moving_n" not in rules or (rules.get("first_shots") or 0) < RUN_N or rules.get("moving_pct") is None:
        return None
    mv = rules["moving_pct"]
    stop = ": stop before you click" if mv > dmwarn.WARN_PCT and not rules.get("recent") else ""
    return f"Moving first shots {mv:.0f} % (≤ {dmwarn.WARN_PCT:.0f}){stop}"


def bell(started: float, moving_n: int | None) -> None:
    """A short sound when his moving first shots grew since the last poll that heard them."""
    if moving_n is None:
        return
    try:
        s = json.loads(STATE.read_text())
    except (OSError, json.JSONDecodeError):
        s = {}
    same = isinstance(s, dict) and s.get("started") == started
    heard = int(s.get("moving") or 0) if same else 0
    if same and moving_n == heard:
        return  # nothing new: no write on every poll
    if moving_n > heard:
        dmwarn._play(SHOT)
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps({"started": started, "moving": moving_n}))
