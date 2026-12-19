"""Shooting numbers shared by coach.analyze, coach.matchflags and coach.roundguide: how fast a gun
may move and still be accurate, and the speed and aim in a lost duel's trace (coach.duels frames:
{"t": s before the death, "me": [x, y, z, yaw, pitch], "killer": [...]})."""
from __future__ import annotations

import math

from coach.weapons import classname

TICKRATE = 64
FIRST_SHOT_GAP = TICKRATE // 2       # a shot with no own shot in the previous 0.5 s = "first shot"
MOVING_FRACTION = 0.34               # CS2: weapons are accurate below ~34 % of their max speed
MAX_SPEED = {  # units/s; default 230 for anything not listed
    "ak47": 215, "m4a1": 225, "m4a1_silencer": 225, "galilar": 215, "famas": 220, "sg556": 210,
    "aug": 220, "awp": 200, "ssg08": 230, "g3sg1": 215, "scar20": 215, "deagle": 230,
    "revolver": 220, "glock": 240, "usp_silencer": 240, "hkp2000": 240, "p250": 240,
    "fiveseven": 240, "tec9": 240, "cz75a": 240, "elite": 240, "mp9": 240, "mac10": 240,
    "mp7": 220, "mp5sd": 235, "ump45": 230, "p90": 230, "bizon": 240, "nova": 220,
    "xm1014": 215, "mag7": 225, "sawedoff": 210, "m249": 195, "negev": 150,
}


def limit(gun: str | None) -> float:
    """The speed (u/s) under which `gun` ('AK-47', 'ak47', 'weapon_ak47') shoots accurately."""
    w = (classname(gun) or "").removeprefix("weapon_")
    return MAX_SPEED.get(w, 230) * MOVING_FRACTION


def frame(frames: list[dict], t: float) -> int:
    """The index of the frame nearest `t`."""
    return min(range(len(frames)), key=lambda i: abs(frames[i]["t"] - t))


def speed(frames: list[dict], t: float) -> float:
    """His ground speed (u/s) at `t` s, from the frames either side of it."""
    i = frame(frames, t)
    a, b = frames[max(i - 1, 0)], frames[min(i + 1, len(frames) - 1)]
    dt = b["t"] - a["t"]
    return math.hypot(b["me"][0] - a["me"][0], b["me"][1] - a["me"][1]) / dt if dt else 0.0


def aim_off(f: dict) -> float:
    """Degrees between where he looked and the killer in frame `f`."""
    me, k = f["me"], f["killer"]
    dx, dy, dz = k[0] - me[0], k[1] - me[1], k[2] - me[2]
    yaw = math.degrees(math.atan2(dy, dx))
    pitch = -math.degrees(math.atan2(dz, math.hypot(dx, dy)))
    dyaw = (me[3] - yaw + 180) % 360 - 180
    return round(math.hypot(dyaw, me[4] - pitch), 1)


def burst(shots: list[float]) -> float | None:
    """The first shot of the last burst (shots less than FIRST_SHOT_GAP apart), None: no shot."""
    if not shots:
        return None
    s = sorted(shots)
    i = len(s) - 1
    while i and s[i] - s[i - 1] <= FIRST_SHOT_GAP / TICKRATE:
        i -= 1
    return s[i]


def facts(trace: dict | None) -> dict | None:
    """A lost duel's numbers: the first shot of his last burst and of the killer's ("mine", "his", s
    before the death), "gap" (mine - his: below 0, he shot first), his "speed" there against his gun's
    "limit", "off" (degrees off the killer as the killer fired) and his "hp"; None without frames."""
    tr = trace or {}
    frames = tr.get("frames") or []
    if not frames:
        return None
    me = tr.get("me") or {}
    mine, his = burst(tr.get("my_shots") or []), burst(tr.get("killer_shots") or [])
    return {"mine": mine, "his": his, "gap": round(mine - his, 2) if mine is not None and his is not None else None,
            "speed": round(speed(frames, mine)) if mine is not None else None, "limit": round(limit(me.get("weapon"))),
            "off": aim_off(frames[frame(frames, his)]) if his is not None else None,
            "gun": me.get("weapon"), "his_gun": (tr.get("killer") or {}).get("weapon"), "hp": me.get("health")}
