"""What stood around each of his deaths, a tick before it (coach.matchflags sorts the deaths by it).

coach.analyze makes one parse_ticks call of FIELDS at each death's tick - 1 and hands the frame
here:

    {death tick: {"mate_dist": units to the nearest living teammate (None: no teammate alive),
                  "nades": the grenades still in his inventory ("flashbang", "smoke", "HE",
                           "molotov", "incendiary"; decoys left out),
                  "seen_by": how many enemies had him spotted (the engine's approximate flag),
                  "won": his side won the round (None: the demo has no round_end for it),
                  "equip": his gear's value (coach.economy; None: no frame of him),
                  "mates_alive", "foes_alive": the others still alive on his side and theirs,
                  "in_hand": the weapon in his hand ("AK-47", "High Explosive Grenade", "knife"; None: no
                             frame of him), coach.roundout,
                  "mate_saw": s from his death when a living teammate first had his killer in sight
                              (the engine's spotted flag), from SIGHT_BEFORE_S before it to
                              SIGHT_AFTER_S after; None: no teammate saw him, no trade was on}}

mate_saw (kuhy, 2026-12-19: "734 units is NOT CLOSE ENOUGH TO TRADE ME, and also it was underground
no way for them to trade me"; a mate 329 u off "behind smoke", one 485 u off with the killer "in
apartments hidden away"): a teammate near him can still have no line to his killer. In his flagged
deaths of 2026-12-19 the mates of those three never saw the killer; the ones who did traded or could.
"""
from __future__ import annotations

import pandas as pd

FIELDS = ["X", "Y", "team_num", "is_alive", "inventory", "approximate_spotted_by", "current_equip_value", "active_weapon_name"]
NADES = {"Flashbang": "flashbang", "Smoke Grenade": "smoke", "High Explosive Grenade": "HE",
         "Molotov": "molotov", "Incendiary Grenade": "incendiary"}
SIDE = {2: "T", 3: "CT"}
TICKRATE = 64
SIGHT_BEFORE_S, SIGHT_AFTER_S = 1.0, 3.0   # a trade comes within seconds (coach.trades: the flag lags 0.5 s)
SIGHT_STEP = 4                             # ticks between the spotted samples, as coach.trades
SIGHT_FIELDS = ["team_num", "is_alive", "approximate_spotted_by"]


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
            "in_hand": str(w) if isinstance(w := row.get("active_weapon_name"), str) else None,
            "mates_alive": len(mates), "foes_alive": int((alive.team_num.isin(SIDE) & (alive.team_num != d.user_team_num)).sum()),
        }
    return out


def _window(t: int) -> range:
    return range(t - int(SIGHT_BEFORE_S * TICKRATE), t + int(SIGHT_AFTER_S * TICKRATE) + 1, SIGHT_STEP)


def sight(parser, my_deaths: pd.DataFrame, player: str) -> dict[int, float | None]:
    """His death's tick -> mate_saw. `my_deaths`: his player_death rows (steam ids as strings);
    `parser`: demoparser2's, asked once for SIGHT_FIELDS at every window's ticks."""
    deaths = [d for d in my_deaths.itertuples() if isinstance(d.attacker_steamid, str) and d.attacker_steamid != player]
    if not deaths:
        return {}
    df = parser.parse_ticks(SIGHT_FIELDS, ticks=sorted({x for d in deaths for x in _window(int(d.tick))}))
    if df is None or "approximate_spotted_by" not in df:  # an empty frame has no columns either
        return {}
    df = df.assign(steamid=df.steamid.map(lambda v: str(v).split(".")[0]))
    rows = {(int(r.tick), r.steamid): r for r in df.itertuples()}
    out: dict[int, float | None] = {}
    for d in deaths:
        t, team = int(d.tick), d.user_team_num
        mates = {s for (_, s), r in rows.items() if r.team_num == team and s != player}
        seen = next((x for x in _window(t) if (k := rows.get((x, d.attacker_steamid))) is not None
                     and any((m := rows.get((x, s))) is not None and m.is_alive == True  # noqa: E712
                             for s in {str(v) for v in _items(k.approximate_spotted_by)} & mates)), None)
        out[t] = None if seen is None else round((seen - t) / TICKRATE, 2)
    return out
