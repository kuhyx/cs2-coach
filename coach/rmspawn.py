"""Recoil Master: he starts at the range with the ladder's rifle, not in the lobby corridor with a
Deagle (idea 1797775445-2; review 1797775445: the first 8.2 min, video 0 to 494 s, went by in the
corridor, the same view 3.8 min apart).

The gun: the map's own cfg (cfg/maps/recoil_master.cfg in its VPK) sets sv_cheats 1, the default
primary "" and the Deagle as secondary, then ends with `execifexists recoil_master/userconfig.cfg`,
a user hook after it. arm() (from coach.launch.target, before the map loads) writes that file in
his cfg folder: the default primary of both teams is the ladder's gun (coach.rmgun: the AK-47
until its 60 rungs are cleared, then the M4A4, then the M4A1-S), so he spawns, and respawns, with it.

The spot: taken once from his own GSI samples, never asked: the first sample with a rifle whose
magazine dropped since the one before (he is spraying at the range) gives its "pos" (feet) and
"fwd" (view), kept in data/spray_spot.json. From then on, at each life's first alive sample
(activity "playing", hp > 0) away from it, follow() (the lock's look, through coach.dmhint) runs
`sv_cheats 1; setpos; setang` there (+ `give` and `use` when the gun in his hands is not the
ladder's) through the bound key (_press: cs2coach_next.cfg + Scroll Lock, as a drill's map switch,
but only while CS2's window is in front: never over the app, never with his keys let go), once a
life. setpos gets the eye (feet + 64): a standing eye if CS2 takes the eye, a short drop if it takes
the feet (the map has no fall damage), never stuck in the floor. Nothing new shows in game.
"""
from __future__ import annotations

import fcntl
import json
import math
import subprocess
import time
from pathlib import Path

from coach import cs2ctl, rmboard, rmgun, rmkeys
from coach import rmladder as R
from coach.paths import ROOT

MAP = "recoil_master"
SPOT = ROOT / "data" / "spray_spot.json"
STATE = ROOT / "data" / "rmspawn.json"
RIFLES = tuple(f"weapon_{g}" for g, _ in R.GUNS)
EYE_Z = 64.0    # a standing eye over the feet (tools/lineups_import.EYE_Z_STAND)
NEAR_U = 300.0  # this close to the spot: already there, no setpos
FRESH_S = 10.0  # a sample older than this: not where he is now
HOOK = "// written by cs2-coach (coach.rmspawn): Recoil Master runs this after its own cfg\n"


def cfg_dir() -> Path | None:
    """His CS2's cfg folder (tests point it away)."""
    return cs2ctl.cfg_dir()


def gun(d: dict) -> str:
    """The ladder's rifle, e.g. "weapon_ak47" (all 180 rungs cleared: the AK-47)."""
    return f"weapon_{R.current(rmgun.load(d)) or R.GUNS[0][0]}"


def arm(d: dict, name: str | None) -> Path | None:
    """Before Recoil Master loads: its user hook gives him the ladder's rifle at every spawn."""
    c = cfg_dir()
    if name != MAP or c is None or not c.is_dir():
        return None
    g = gun(d)
    f = c / MAP / "userconfig.cfg"
    f.parent.mkdir(exist_ok=True)
    f.write_text(HOOK + f"mp_ct_default_primary {g}\nmp_t_default_primary {g}\n" + rmboard.hook() + rmkeys.cfg())
    rmboard.write(c, rmgun.load(d))
    return f


def spot() -> dict | None:
    """The saved spot {"pos", "fwd", ...}, or None."""
    try:
        s = json.loads(SPOT.read_text())
    except (OSError, ValueError):
        return None
    ok = isinstance(s, dict) and all(isinstance(s.get(k), list) and len(s[k]) == 3 for k in ("pos", "fwd"))
    return s if ok else None


def capture(ss: list[dict]) -> dict | None:
    """His first spray with a rifle: where he stood and looked (None: no spray yet)."""
    for p, s in zip(ss, ss[1:]):
        if (s.get("gun") in RIFLES and s["gun"] == p.get("gun") and isinstance(s.get("ammo"), int)
                and isinstance(p.get("ammo"), int) and s["ammo"] < p["ammo"] and s.get("pos") and s.get("fwd")):
            return {"pos": s["pos"], "fwd": s["fwd"], "gun": s["gun"], "t": s["t"]}
    return None


def place(sp: dict, now_gun: str | None, want: str) -> str:
    """The console line that puts him on the spot, looking where he sprayed."""
    x, y, z = sp["pos"]
    fx, fy, fz = sp["fwd"]
    pitch = -math.degrees(math.asin(max(-1.0, min(1.0, fz))))
    yaw = math.degrees(math.atan2(fy, fx))
    cmds = ["sv_cheats 1", f"setpos {x:.1f} {y:.1f} {z + EYE_Z:.1f}", f"setang {pitch:.1f} {yaw:.1f} 0"]
    if now_gun != want:
        cmds += [f"give {want}", f"use {want}"]
    return "; ".join(cmds)


def _alive(s: dict) -> bool:
    return (s.get("hp") or 0) > 0 and s.get("activity") == "playing"


def _life(ss: list[dict]) -> float:
    """When his current life began: the first alive sample after his last death."""
    dead = [i for i, s in enumerate(ss) if not _alive(s)]
    return ss[dead[-1] + 1 if dead else 0]["t"]


def _load(started: float) -> dict:
    try:
        s = json.loads(STATE.read_text())
    except (OSError, ValueError):
        s = {}
    return s if isinstance(s, dict) and s.get("started") == started else {"started": started, "done": []}


def _press(cmd: str) -> bool:
    """Run `cmd` in his CS2 through the bound key; False if CS2 is not the window in front."""
    d = cs2ctl.cfg_dir()
    if d is None or not d.is_dir():
        return False
    (d / cs2ctl.NEXT_CFG).write_text(f"// written by cs2-coach: Recoil Master's spot (coach.rmspawn)\n{cmd}\n")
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


def follow(a: dict, ev: dict, now: float | None = None) -> None:
    """Each look of the lock on a Recoil Master session: capture the spot, or put him on it once
    a life (module doc). Says nothing (None): the strip and the game get no new line."""
    from coach.practice import _samples  # late: practice imports this module's caller
    now = now or time.time()
    if not ev.get("on_map"):
        return None
    rmboard.write(cfg_dir(), (ev.get("log") or {}).get("ladder"))  # a clear: his key's board moves on
    ss = [s for s in _samples() if s.get("t", 0) >= a["started"] and s.get("me") and str(s.get("map") or "").endswith(MAP)]
    if not ss:
        return None
    STATE.parent.mkdir(parents=True, exist_ok=True)
    with open(STATE.with_suffix(".lock"), "w") as lk:  # the lock and the app look at once: one press
        fcntl.flock(lk, fcntl.LOCK_EX)
        if (sp := spot()) is None:
            if new := capture(ss):
                SPOT.write_text(json.dumps(new | {"map": MAP}) + "\n")
            return None
        last, st = ss[-1], _load(a["started"])
        if not _alive(last) or now - last["t"] > FRESH_S or (life := _life(ss)) in st["done"]:
            return None
        if (last.get("pos") and math.dist(last["pos"], sp["pos"]) <= NEAR_U) \
                or _press(place(sp, last.get("gun"), gun(_drill(a["drill"])))):
            st["done"].append(life)
            STATE.write_text(json.dumps(st))
    return None


def _drill(drill_id: str) -> dict:
    """The session's drill as planned (the ladder pointer's fallback reads its workshop ids)."""
    from coach.gui_data import plan  # late: gui_data imports the practice modules
    return next((d for d in plan()["drills"] if d.get("id") == drill_id), {})
