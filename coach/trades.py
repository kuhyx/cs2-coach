"""Trade chances from a demo: a teammate died near kuhy while he was alive (coach.tradedrill).

kuhy's matches show few trades (one trade kill a match, 7-33 % of his deaths traded). A chance
is a mate's death to an enemy's gun with kuhy alive, on the mate's team, within NEAR of where the
mate fell. For each: where all three stood (kuhy a tick before, the mate and the killer at the
death), the killer's gun and kuhy's, and what came of it in TRADE_S:

    {"round", "tick", "place", "outcome": "traded|mate_traded|died|missed",
     "me": {"weapon", "pos": [x, y, z], "ang": [pitch, yaw]}, "mate": {"pos", "ang"},
     "killer": {"weapon", "pos", "ang"}, "headshot" (his kill of the mate), "dist", "killer_dist"}

traded: he killed the killer; mate_traded: another mate did; died: the killer killed him too;
missed: the killer lived.
"""
from __future__ import annotations

import math

import pandas as pd

TICKRATE = 64
TRADE_S = 5.0                 # as coach.analyze.TRADE_WINDOW
NEAR = 1000.0                 # units from kuhy to the mate's body
NOT_GUNS = ("knife", "bayonet", "grenade", "flashbang", "molotov", "decoy", "c4", "taser", "inferno", "world")
_ME = ["X", "Y", "Z", "yaw", "pitch", "team_num", "is_alive", "active_weapon_name"]


def _pose(r: object, who: str) -> tuple[list[float], list[float]]:
    g = lambda k: round(float(getattr(r, f"{who}_{k}")), 1)  # noqa: E731
    return [g("X"), g("Y"), g("Z")], [g("pitch"), g("yaw")]


def outcome(deaths: pd.DataFrame, tick: int, killer: str, player: str) -> str:
    """What came of the chance in TRADE_S: the first death of the killer, or of him by the killer."""
    later = deaths[(deaths.tick > tick) & (deaths.tick <= tick + TRADE_S * TICKRATE)].sort_values("tick")
    for r in later.itertuples():
        if r.user_steamid == killer:
            return "traded" if r.attacker_steamid == player else "mate_traded"
        if r.user_steamid == player and r.attacker_steamid == killer:
            return "died"
    return "missed"


def chances(parser, deaths: pd.DataFrame, player: str) -> list[dict]:
    """The trade chances of a match. `deaths`: coach.analyze's player_death frame (steam ids
    as strings, user_/attacker_ X Y Z yaw pitch team_num last_place_name)."""
    if not len(deaths):
        return []
    weapon = deaths.weapon.astype(str)
    cand = deaths[(deaths.user_steamid != player) & deaths.attacker_steamid.notna() & (deaths.attacker_steamid != player)
                  & (deaths.attacker_steamid != deaths.user_steamid) & (deaths.attacker_team_num != deaths.user_team_num)
                  & ~weapon.str.contains("|".join(NOT_GUNS))]
    if not len(cand):
        return []
    pos = parser.parse_ticks(_ME, players=[int(player)], ticks=sorted({int(t) - 1 for t in cand.tick}))
    if pos is None or not len(pos):
        return []
    me_at = {int(r.tick): r for r in pos.itertuples()}
    out = []
    for r in cand.itertuples():
        m = me_at.get(int(r.tick) - 1)
        if m is None or not m.is_alive or m.team_num != r.user_team_num:
            continue
        try:
            dist = math.hypot(m.X - r.user_X, m.Y - r.user_Y)
            mate, killer = _pose(r, "user"), _pose(r, "attacker")
            me = ([round(float(m.X), 1), round(float(m.Y), 1), round(float(m.Z), 1)],
                  [round(float(m.pitch), 1), round(float(m.yaw), 1)])
        except (TypeError, ValueError, AttributeError):  # a value or a column missing
            continue
        if math.isnan(dist) or dist > NEAR or any(math.isnan(v) for p in (*mate, *killer, *me) for v in p):
            continue
        out.append({
            "round": int(r.total_rounds_played), "tick": int(r.tick), "place": r.user_last_place_name,
            "outcome": outcome(deaths, int(r.tick), r.attacker_steamid, player),
            "me": {"weapon": str(m.active_weapon_name), "pos": me[0], "ang": me[1]},
            "mate": {"pos": mate[0], "ang": mate[1]},
            "killer": {"weapon": str(r.weapon), "pos": killer[0], "ang": killer[1]},
            "headshot": bool(getattr(r, "headshot", False)),
            "dist": round(dist), "killer_dist": round(math.hypot(m.X - r.attacker_X, m.Y - r.attacker_Y)),
        })
    return out
