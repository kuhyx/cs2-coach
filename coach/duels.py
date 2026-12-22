"""The last seconds of each lost duel, from the demo: enough to replay it.

coach.analyze finds the lost duels (my deaths to an enemy's gun); this adds to
each one a "trace":

    {"me":     {"weapon", "health", "armor", "helmet"},   at the start of the trace
     "killer": {"weapon", "health", "armor", "helmet"},
     "frames": [{"t", "me": [x, y, z, yaw, pitch], "killer": [...]}, ...],   t: s before the death (<= 0)
     "killer_shots": [t, ...], "my_shots": [t, ...],
     "my_hits": [{"t", "hitgroup", "dmg", "hp": the killer's HP left}, ...],   his gun's hits on the killer (player_hurt)
     "my_ammo": rounds in his gun's magazine as he died (None: no gun in the trace)}

A peek drill can then put both players where they were TRACE_S before the
death, with the same guns and health, and move the killer the way he moved.
"""
from __future__ import annotations

import math

import pandas as pd

TICKRATE = 64
TRACE_S = 4.0
STEP = 4                      # ticks between frames: 16 frames a second
_POS = ["X", "Y", "Z", "yaw", "pitch"]
NOT_GUNS = ("knife", "bayonet", "grenade", "flashbang", "molotov", "decoy", "c4", "taser", "incgrenade", "bomb")
_STATE = ["health", "armor_value", "has_helmet", "active_weapon_name", "active_weapon_ammo"]


def _num(v: object) -> float | None:
    try:
        f = float(v)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    return None if math.isnan(f) else f


def _name(v: object) -> str:
    """A weapon name; '' for none (a dead player's is NaN)."""
    return "" if v is None or (isinstance(v, float) and math.isnan(v)) or str(v) == "nan" else str(v)


def _loadout(row: pd.Series | None) -> dict:
    if row is None:
        return {}
    w = _name(row.get("active_weapon_name"))
    return {"weapon": w or None, "health": int(_num(row.get("health")) or 0),
            "armor": int(_num(row.get("armor_value")) or 0), "helmet": bool(row.get("has_helmet"))}


def _is_gun(r: pd.Series | None) -> bool:
    w = _name(r.get("active_weapon_name")) if r is not None else ""
    return bool(w) and not any(x in w.lower() for x in NOT_GUNS)


def _gun(rows: dict, who: str, start: int, end: int) -> dict:
    """The last gun (not knife/grenade/bomb) the player held in the trace, newest first."""
    for t in range(end, start - 1, -STEP):
        if _is_gun(r := rows.get((who, t))):
            return {"weapon": _name(r.get("active_weapon_name"))}  # type: ignore[union-attr]
    return {}


def _ammo(rows: dict, who: str, start: int, end: int) -> int | None:
    """The rounds in the magazine of the last gun he held in the trace (a dead player's row has none)."""
    for t in range(end, start - 1, -STEP):
        if _is_gun(r := rows.get((who, t))) and (n := _num(r.get("active_weapon_ammo"))) is not None:  # type: ignore[union-attr]
            return int(n)
    return None


def _hits(hurts: pd.DataFrame | None, player: str, killer: str, start: int, end: int) -> list[dict]:
    """His gun's hits on `killer` from tick `start` to the death at `end`: t (s before it), hitgroup, damage, HP left."""
    if hurts is None or not len(hurts):
        return []
    h = hurts[(hurts.attacker_steamid == player) & (hurts.user_steamid == killer) & (hurts.tick >= start) & (hurts.tick <= end)]
    return [{"t": round((int(r.tick) - end) / TICKRATE, 3), "hitgroup": str(r.hitgroup), "dmg": int(r.dmg_health),
             "hp": int(r.health)} for r in h.sort_values("tick").itertuples()
            if not any(x in str(r.weapon).lower() for x in (*NOT_GUNS, "inferno", "world"))]


def _pose(row: pd.Series | None) -> list[float] | None:
    if row is None:
        return None
    vals = [_num(row.get(k)) for k in _POS]
    return None if any(v is None for v in vals) else [round(v, 1) for v in vals]  # type: ignore[arg-type]


def add_traces(parser, duels: list[dict], player: str, fires: pd.DataFrame, hurts: pd.DataFrame | None = None) -> None:
    """Fill duel["trace"] in place; one parse_ticks call for every duel. `hurts`: coach.analyze's player_hurt rows."""
    span = int(TRACE_S * TICKRATE)
    want = [d for d in duels if d.get("killer")]
    if not want:
        return
    ticks = sorted({t for d in want for t in range(d["tick"] - span, d["tick"] + 1, STEP)} | {d["tick"] for d in want})
    players = sorted({int(player), *(int(d["killer"]) for d in want)})
    df = parser.parse_ticks(_POS + _STATE, players=players, ticks=ticks)
    if df is None or not len(df):
        return
    df["steamid"] = df["steamid"].astype(str)
    rows = {(r["steamid"], int(r["tick"])): r for _, r in df.iterrows()}
    shots = fires[["tick", "user_steamid"]] if len(fires) else pd.DataFrame(columns=["tick", "user_steamid"])
    for d in want:
        start, end = d["tick"] - span, d["tick"]
        frames = []
        for t in range(start, end + 1, STEP):
            me, k = _pose(rows.get((player, t))), _pose(rows.get((d["killer"], t)))
            if me and k:
                frames.append({"t": round((t - end) / TICKRATE, 3), "me": me, "killer": k})
        if not frames:
            continue
        first = round(frames[0]["t"] * TICKRATE) + end
        win = shots[(shots.tick >= start) & (shots.tick <= end)]
        d["trace"] = {  # health/armor as the trace starts; the gun as the duel happens (knives out before)
            "me": _loadout(rows.get((player, first))) | _gun(rows, player, start, end),
            "killer": _loadout(rows.get((d["killer"], first))) | _gun(rows, d["killer"], start, end),
            "frames": frames,
            "killer_shots": [round((int(t) - end) / TICKRATE, 3) for t in win[win.user_steamid == d["killer"]].tick],
            "my_shots": [round((int(t) - end) / TICKRATE, 3) for t in win[win.user_steamid == player].tick],
            "my_hits": _hits(hurts, player, d["killer"], start, end), "my_ammo": _ammo(rows, player, start, end),
        }
