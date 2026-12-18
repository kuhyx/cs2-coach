"""Rule deathmatch, live: the moving warning on a rolling window (review 1797520982: he found out
only after 10 minutes, yet the habit forms within the session, and his moving rate rose all day).

Every EVERY_S it looks at the moving share of his last RECENT_N first shots (rules["recent"],
coach.dmhint.recent from coach.dmdrill.judge). Over WARN_PCT the lock's strip says
"STOP before click: last 15 moving N %" (coach.dmhint.warning) and a short sound plays as it comes on;
it holds until the next look and clears once he is at or under WARN_PCT again. The lock asks
`coach.practice --live` every 5 s, each call a process of its own (the app's gui another), so
the last look lives in data/dmwarn.json, keyed by the session's start.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

from coach.paths import ROOT
from coach.report import TARGETS

RECENT_N = 15                 # his last first shots the live warning looks at
WARN_PCT = TARGETS["moving_first_shots_pct"][0]  # % moving among them: warn
EVERY_S = 30.0                # a look at most this often: no flicker, one sound per turn on
STATE = ROOT / "data" / "dmwarn.json"
SOUND = Path("/usr/share/sounds/freedesktop/stereo/dialog-warning.oga")


def _load() -> dict:
    try:
        s = json.loads(STATE.read_text())
    except (OSError, json.JSONDecodeError):
        return {}
    return s if isinstance(s, dict) else {}


def _play(sound: Path = SOUND) -> None:
    """A short sound (the warning's, or coach.dmrun's bell), detached and silent: the lock reads the coach's stdout to its end, so
    the player must not hold it, nor be waited for."""
    try:
        subprocess.Popen(["paplay", str(sound)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        pass  # no player: the strip still says it


def held(started: float, recent: dict | None, now: float) -> dict | None:
    """The window warned on now (rules["recent"] of the last look, over WARN_PCT), else None.
    A new look every EVERY_S, or at once in a new session; the sound as the warning comes on."""
    s = _load()
    same = s.get("started") == started
    if same and now - float(s.get("t") or 0) < EVERY_S:
        return s.get("on")
    on = recent if recent and recent["moving_pct"] > WARN_PCT else None
    if on and not (same and s.get("on")):
        _play()
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps({"started": started, "t": now, "on": on}))
    return on
