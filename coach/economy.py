"""Economy, the demo guides' fifth category of mistake (kuhy, 2026-12-19: "Economy mistakes aren't
covered, because the demo reading doesn't collect money data yet. well make it please, economy is
important lets make it a part of it").

What the guides check: csdb.gg "Check if your buy decisions aligned with your team's economy and
the round context"; mapsense.gg "Were buys synchronised? Did force buys and saves follow a plan?";
tapin.gg "bad saves, or expensive rounds", "money next round"; boosteria.org "If the enemy is on a
weak buy, careless anti-eco spacing can swing the game", "Did I force low-percentage hero plays that
damaged future rounds?" (rankrise.net has no economy part; recoilanalytics.com would not load).

coach.analyze reads FIELDS (demoparser2) for everyone at each round's buytime_ended, when the buys
are done:

    rounds: [{"round": 1-based, "side", "tick", "start": his money at the round's start, "spent",
              "buy": his gear's value, "left": money kept, "dropped": bought for a teammate,
              "kind": eco|force|full, "mates": [[a mate's gear, his start money], ...] (by gear),
              "foes": {steamid: gear}}]

The kinds (coach.matchflags.KINDS, category "economy"): a round where his buy broke from the team's
(buy_alone: he bought while they saved; save_alone: he saved, with the money for a full buy, while
they bought; no_drop: rifle money kept while a broke mate saved beside a buying team), and his
deaths that cost money (save: died with a full loadout down 2+ in a round they lost; anti_eco: died
with a full loadout to an enemy on an eco).
"""
from __future__ import annotations

import pandas as pd

FIELDS = ["current_equip_value", "start_balance", "balance", "cash_spent_this_round", "round_start_equip_value",
          "team_num"]
SIDE = {2: "T", 3: "CT"}
ECO = 1500       # gear under this: a save (a pistol, maybe armor)
FORCE = 2000     # spent at least this: a buy
FULL = 3700      # gear from this: rifle and armor; money from this buys them
PISTOL = 1000    # start money at most this: a pistol round, everyone the same
DROP = 1000      # spent this much more than his gear gained: a weapon bought for a mate
DOWN = 2         # enemies alive minus his side's alive: a lost fight worth saving from


def kind(v: int) -> str:
    return "eco" if v < ECO else "full" if v >= FULL else "force"


def _int(v: object) -> int:
    return 0 if v is None or pd.isna(v) else int(v)


def numbers(buys: pd.DataFrame, freeze: pd.DataFrame | None) -> dict[int, int]:
    """buytime_ended tick -> its round (1-based), from the last round_freeze_end before it: a round
    over before buy time ends (match730's 14th) already counts the next one."""
    fz = sorted((int(f.tick), int(f.total_rounds_played)) for f in freeze.itertuples()) if freeze is not None else []
    out = {}
    for b in buys.itertuples():
        before = [n for t, n in fz if t <= int(b.tick)]
        out[int(b.tick)] = (before[-1] if before else int(b.total_rounds_played)) + 1
    return out


def rounds(frame: pd.DataFrame, buys: pd.DataFrame, player: str, freeze: pd.DataFrame | None = None) -> list[dict]:
    """`frame`: FIELDS at each tick of `buys` (the buytime_ended events), steam ids as strings;
    `freeze`: the round_freeze_end events."""
    rn = numbers(buys, freeze)
    out = []
    for t, g in frame.groupby("tick"):
        g = g.drop_duplicates("steamid")
        me = g[g.steamid == player]
        if int(t) not in rn or not len(me):
            continue
        m = me.iloc[0]
        team = _int(m.team_num)
        buy, spent = _int(m.current_equip_value), _int(m.cash_spent_this_round)
        mates = g[(g.team_num == team) & (g.steamid != player)]
        out.append({"round": rn[int(t)], "side": SIDE.get(team), "tick": int(t), "start": _int(m.start_balance),
                    "spent": spent, "buy": buy, "left": _int(m.balance), "kind": kind(buy),
                    "dropped": d if (d := spent - buy + _int(m.round_start_equip_value)) >= DROP else 0,
                    "mates": sorted([_int(b), _int(s)] for b, s in zip(mates.current_equip_value, mates.start_balance)),
                    "foes": {s: _int(v) for s, v, n in zip(g.steamid, g.current_equip_value, g.team_num) if _int(n) != team}})
    last = {r["round"]: r for r in sorted(out, key=lambda r: r["tick"])}  # a round restarted: its last buy
    return [last[k] for k in sorted(last)]


def _eco(r: dict) -> dict:
    return {k: r[k] for k in ("start", "spent", "buy", "left", "kind", "dropped", "mates")}


def _round(r: dict, k: str, why: str, score: float, won: bool | None) -> dict:
    return {"tick": r["tick"], "round": r["round"], "place": None, "killer_weapon": None, "won": won, "nades": [],
            "mate_dist": None, "seen_by": 0, "reasons": {k: why}, "score": {k: score}, "eco": _eco(r)}


def buy(r: dict, won: bool | None) -> dict | None:
    """The moment of round `r` if his buy broke from the team's, else None."""
    mates = r["mates"]
    n = len(mates)
    if r["start"] <= PISTOL or n < 2:
        return None
    saving = sum(b < ECO for b, _ in mates)
    full = sum(b >= FULL for b, _ in mates)
    if r["spent"] >= FORCE and saving >= n - 1:
        how = "full-bought" if r["buy"] >= FULL else "forced"
        return _round(r, "buy_alone", f"you {how} (${r['spent']}) while {saving} of {n} teammates saved", r["spent"], won)
    if r["buy"] < ECO and r["start"] >= FULL and full >= n - 1:
        return _round(r, "save_alone", f"you saved with ${r['start']} while {full} of {n} teammates full-bought",
                      r["start"], won)
    broke = [s for b, s in mates if b < ECO and s < FULL]
    if r["left"] >= FULL and broke and full >= 2 and not r["dropped"]:
        return _round(r, "no_drop", f"you kept ${r['left']} while a teammate with ${min(broke)} saved beside "
                                    f"{full} buying: a drop gets him a rifle", r["left"], won)
    return None


def death(m: dict, r: dict | None, c: dict, killer: str | None, nxt: dict | None) -> None:
    """Add the economy reasons of death moment `m` (`r`: its round, `c`: coach.deathctx's, `nxt`:
    his next round)."""
    gear = c.get("equip")
    if r is None or gear is None:
        return
    m["eco"] = _eco(r) | {"gear": gear, "next_start": nxt["start"] if nxt else None,
                          "killer_buy": r["foes"].get(killer), "alive": [c.get("mates_alive"), c.get("foes_alive")]}
    us, them = (c.get("mates_alive") or 0) + 1, c.get("foes_alive") or 0
    if m["won"] is False and gear >= FULL and them - us >= DOWN:
        then = f"; you started the next round with ${nxt['start']}" if nxt else ""
        m["reasons"]["save"] = f"died with ${gear} of gear at {us} v {them} in a round you lost: saved, it was your next buy{then}"
        m["score"]["save"] = gear
    kb = m["eco"]["killer_buy"]
    if kb is not None and kb < FORCE and gear >= FULL:
        m["reasons"]["anti_eco"] = f"died with ${gear} of gear to an enemy on a ${kb} buy: an eco's kill"
        m["score"]["anti_eco"] = gear - kb


def add(ms: list[dict], rs: list[dict], ctx: dict[int, dict], killers: dict[int, str | None],
        winners: dict[int, str]) -> list[dict]:
    """The moments `ms` (coach.deathkinds) with the economy reasons on his deaths and the rounds whose
    buy broke from the team's, by tick. `killers`: death tick -> its killer; `winners`: round -> side."""
    by = {r["round"]: r for r in rs}
    won = {r["round"]: winners[r["round"]] == r["side"] if r["round"] in winners else None for r in rs}
    for m in ms:
        if m["tick"] in killers:
            death(m, by.get(m["round"]), ctx.get(m["tick"], {}), killers[m["tick"]], by.get(m["round"] + 1))
    extra = [x for r in rs if (x := buy(r, won[r["round"]]))]
    return sorted(ms + extra, key=lambda m: m["tick"])
