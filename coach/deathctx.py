"""What stood around each of his deaths, a tick before it (coach.matchflags sorts the deaths by it).

coach.analyze makes one parse_ticks call of FIELDS at each death's tick - 1 and hands the frame
here:

    {death tick: {"mate_dist": units to the nearest living teammate (None: no teammate alive),
                  "nades": the grenades still in his inventory ("flashbang", "smoke", "HE",
                           "molotov", "incendiary"; decoys left out),
                  "seen_by": how many enemies had him spotted (the engine's approximate flag),
                  "won": his side won the round (None: the demo has no round_end for it),
                  "equip": his gear's value (coach.economy; None: no frame of him),
                  "mates_alive", "foes_alive": the others still alive on his side and theirs}}
"""
from __future__ import annotations

import pandas as pd

FIELDS = ["X", "Y", "team_num", "is_alive", "inventory", "approximate_spotted_by", "current_equip_value"]
NADES = {"Flashbang": "flashbang", "Smoke Grenade": "smoke", "High Explosive Grenade": "HE",
         "Molotov": "molotov", "Incendiary Grenade": "incendiary"}
SIDE = {2: "T", 3: "CT"}


def _items(v: object) -> list[str]:
    """A list column's value (a list or an array; NaN or None when the column has none)."""
    return [str(x) for x in v] if v is not None and not isinstance(v, float) else []


def winners(rounds_end: pd.DataFrame) -> dict[int, str]:
    """1-based round -> the side that won it ("T"/"CT"); {} for a demo without round_end."""
    if not {"round", "winner"} <= set(rounds_end.columns):
        return {}
    return {int(r.round): str(r.winner) for r in rounds_end.itertuples()}


def context(pos: pd.DataFrame, my_deaths: pd.DataFrame, player: str, rounds_end: pd.DataFrame) -> dict[int, dict]:
    """`pos`: the FIELDS frame at every death's tick - 1, steam ids as strings."""
    won = winners(rounds_end)
    out = {}
    for d in my_deaths.itertuples():
        snap = pos[pos.tick == int(d.tick) - 1]
        alive = snap[snap.is_alive == True]  # noqa: E712
        mates = alive[(alive.team_num == d.user_team_num) & (alive.steamid != player)]
        dist = ((mates.X - d.user_X) ** 2 + (mates.Y - d.user_Y) ** 2) ** 0.5
        me = snap[snap.steamid == player]
        row = me.iloc[0] if len(me) else pd.Series(dtype=object)
        side = SIDE.get(d.user_team_num)
        rnd = int(d.total_rounds_played) + 1
        out[int(d.tick)] = {
            "mate_dist": round(float(dist.min())) if len(mates) else None,
            "nades": [NADES[n] for n in _items(row.get("inventory")) if n in NADES],
            "seen_by": len(_items(row.get("approximate_spotted_by"))),
            "won": won[rnd] == side if rnd in won and side else None,
            "equip": int(v) if (v := row.get("current_equip_value")) is not None and not pd.isna(v) else None,
            "mates_alive": len(mates), "foes_alive": int((alive.team_num.isin(SIDE) & (alive.team_num != d.user_team_num)).sum()),
        }
    return out
