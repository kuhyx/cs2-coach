"""Rule deathmatch: a POV demo of each DM map, recorded by his own CS2 (review 1797584299: the
session had no demo, so a first shot's stop came only from key timing and his crosshair height
only from 12 stills).

CS2 on Linux opens no console to the coach (coach.cs2ctl), but autoexec and the map-load hook
bind Scroll Lock to `exec cs2coach_next`, as for a drill's map switch. follow() writes the console
line into cs2coach_next.cfg and presses that key, only while CS2's window is in front (never over
the app, never with his keys let go: no --clearmodifiers):

  his map's first live sample (rules["maps"] gets a new map, coach.dmmaps)
        `record cs2coach_dm_<YYYYmmdd_HHMMSS>` (the time it starts; a map before it: `stop` first)
  off the map (CS2's menu)    `stop`
  the session's end           `stop` (coach.recording.stop -> stop())

Pressed and still no demo file in CS2's game/csgo/ after CHECK_S: pressed again every CHECK_S
and the lock's strip says OFF (coach.dmhint), so he presses Scroll Lock himself (the key that
already runs the coach's cfg; no new F7 bind). The lock asks every 5 s, each ask a process of
its own, so the state lives in data/dmdemo.json, keyed by the session's start.
After the session coach.dmdemoread reads the demos into each map of rules["maps"].
"""
from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path

from coach import cs2ctl
from coach.paths import ROOT

STATE = ROOT / "data" / "dmdemo.json"
NAME = "cs2coach_dm_"
STAMP = "%Y%m%d_%H%M%S"
CHECK_S = 10.0     # pressed this long ago and no file: press again, and the strip says OFF
OPEN_S = 10.0      # the last on-map window ended this recently: he is on the map now
OFF = "Demo not recording: press Scroll Lock"


def folder() -> Path | None:
    """His CS2's game/csgo, where `record` writes (None: no CS2)."""
    d = cs2ctl.cfg_dir()
    return d.parent if d is not None and d.is_dir() else None


def _load() -> dict:
    try:
        s = json.loads(STATE.read_text())
    except (OSError, json.JSONDecodeError):
        return {}
    return s if isinstance(s, dict) else {}


def _save(s: dict) -> None:
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(s))


def _press(cmd: str) -> bool:
    """Run `cmd` in his CS2 through the bound key; False if CS2 is not the window in front."""
    d = cs2ctl.cfg_dir()
    if d is None or not d.is_dir():
        return False
    (d / cs2ctl.NEXT_CFG).write_text(f"// written by cs2-coach: the DM demo (coach.dmdemo)\n{cmd}\n")
    try:
        act = subprocess.run(["xdotool", "getactivewindow"], capture_output=True, text=True, timeout=5,
                             check=False).stdout.strip()
        win = cs2ctl.cs2_window()
        if not act or act != win:
            return False
        return subprocess.run(["xdotool", "key", cs2ctl.NEXT_KEY], capture_output=True, timeout=5,
                              check=False).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def _missing(name: str) -> bool:
    """No demo file of this name yet (unknown without CS2: not missing)."""
    f = folder()
    return f is not None and not (f / f"{name}.dem").exists()


def follow(a: dict, ev: dict, now: float | None = None) -> str | None:
    """Each look of the lock on a DM session: start, stop or check the map's demo (module doc);
    the strip's warning, or None."""
    now = now or time.time()
    s = _load()
    if s.get("started") != a["started"]:
        s = {"started": a["started"], "key": None, "name": None, "t": 0, "since": 0, "names": []}
    maps = (ev.get("rules") or {}).get("maps") or []
    wins = ev.get("wins") or []
    live = bool(ev.get("on_map") and maps and wins and now - wins[-1][1] <= OPEN_S)
    say = None
    if not ev.get("on_map"):
        if s["name"]:  # a disconnect ends it anyway: stopped whether the key got there or not
            _press("stop")
        s |= {"key": None, "name": None}
    elif live and maps[-1]["start"] != s["key"]:
        name = NAME + time.strftime(STAMP, time.localtime(now))
        _press(("stop\n" if s["name"] else "") + f"record {name}")
        s |= {"key": maps[-1]["start"], "name": name, "t": now, "since": now, "names": s["names"] + [name]}
    elif live and s["name"] and _missing(s["name"]):
        if now - s["t"] >= CHECK_S:
            _press(f"record {s['name']}")
            s["t"] = now
        say = OFF if now - s["since"] >= CHECK_S else None
    _save(s)
    return say


def stop() -> None:
    """The session ended: its demo stops (if one runs and CS2 is in front; else his disconnect stops it)."""
    s = _load()
    if s.get("name"):
        _press("stop")
        _save(s | {"key": None, "name": None})
