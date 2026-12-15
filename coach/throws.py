"""Grenade throws from a demo: where kuhy stood and aimed, and where each nade burst.

coach.analyze passes its `weapon_fire` rows (player props FIRE_PROPS, steamids already
mapped, warmup dropped) and the detonate events (parse_events of EVENTS). A throw is
his `weapon_fire` with a grenade; it pairs with the next burst of the same kind that
he threw, within MAX_FLIGHT ticks (first in, first out, each burst used once):

    {"nade", "round", "side": "T"|"CT"|None, "place", "tick",
     "from": [x, y, z, yaw, pitch], "vel": [vx, vy, vz],
     "land": [x, y, z] | None, "air_s": float | None}

`land` is None when no burst fits (a decoy in a demo with no decoy events, or the
round ended first). coach.nadedrill groups these into lineup spots.
"""
from __future__ import annotations

import math

TICKRATE = 64
MAX_FLIGHT = 20 * TICKRATE
BURST = {"smokegrenade": "smokegrenade_detonate", "flashbang": "flashbang_detonate",
         "hegrenade": "hegrenade_detonate", "molotov": "inferno_startburn",
         "incgrenade": "inferno_startburn", "decoy": "decoy_detonate"}
EVENTS = sorted(set(BURST.values()))
SIDES = {2: "T", 3: "CT"}
FIRE_PROPS = ["X", "Y", "Z", "yaw", "pitch", "velocity_X", "velocity_Y", "velocity_Z", "team_num",
              "last_place_name"]


def _num(v: object) -> float | None:
    try:
        f = float(v)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    return None if math.isnan(f) else round(f, 1)


def bursts(events: dict, player: str) -> dict[str, list[tuple[int, list[float]]]]:
    """Event name -> his bursts [(tick, [x, y, z])], in tick order."""
    out: dict[str, list[tuple[int, list[float]]]] = {}
    for ev in EVENTS:
        df = events.get(ev)
        if df is None or not len(df) or "user_steamid" not in df.columns:
            continue
        mine = df[df.user_steamid == player]
        out[ev] = sorted((int(r.tick), [_num(r.x), _num(r.y), _num(r.z)]) for r in mine.itertuples())
    return out


def find(events: dict, fires, player: str) -> list[dict]:
    """His throws in tick order, each with its burst (see the module doc)."""
    bs = bursts(events, player)
    used: set[tuple[str, int]] = set()
    out = []
    if fires is None or not len(fires) or "user_X" not in fires.columns:
        return out
    mine = fires[fires.user_steamid == player].sort_values("tick")
    for r in mine.itertuples():
        nade = str(r.weapon).removeprefix("weapon_")
        ev = BURST.get(nade)
        pos = [_num(getattr(r, f"user_{k}", None)) for k in ("X", "Y", "Z", "yaw", "pitch")]
        if not ev or None in pos:
            continue
        t = int(r.tick)
        land = air = None
        for i, (bt, at) in enumerate(bs.get(ev, [])):
            if (ev, i) not in used and t < bt <= t + MAX_FLIGHT:
                used.add((ev, i))
                land, air = at, round((bt - t) / TICKRATE, 2)
                break
        team = _num(getattr(r, "user_team_num", None))
        place = getattr(r, "user_last_place_name", None)
        out.append({
            "nade": nade, "round": int(r.total_rounds_played), "side": SIDES.get(int(team)) if team else None,
            "place": place if isinstance(place, str) and place else None, "tick": t, "from": pos,
            "vel": [_num(getattr(r, f"user_velocity_{k}", 0)) or 0.0 for k in "XYZ"],
            "land": land, "air_s": air,
        })
    return out
