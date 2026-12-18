"""Per-match metrics for one player from a CS2 demo (demoparser2).

Usage: python -m coach.analyze DEMO [--player STEAMID64] [--save]
"""
from __future__ import annotations

import argparse
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd
from demoparser2 import DemoParser

from coach import roundpaths, throws, trades
from coach.duels import add_traces
from coach.paths import MATCHES, steamid64

TICKRATE = 64
TRADE_WINDOW = 5 * TICKRATE          # kill of the killer within 5 s counts as a trade
FIRST_SHOT_GAP = TICKRATE // 2       # a shot with no own shot in the previous 0.5 s = "first shot"
ISOLATED_DIST = 1200.0               # nearest living teammate farther than this = lurk/isolated
MOVING_FRACTION = 0.34               # CS2: weapons are accurate below ~34 % of their max speed
UTILITY_WEAPONS = {"hegrenade", "inferno", "molotov", "incgrenade"}
NON_GUNS = ("knife", "bayonet", "grenade", "flashbang", "molotov", "decoy", "c4", "taser", "incgrenade")
MAX_SPEED = {  # units/s; default 230 for anything not listed
    "ak47": 215, "m4a1": 225, "m4a1_silencer": 225, "galilar": 215, "famas": 220, "sg556": 210,
    "aug": 220, "awp": 200, "ssg08": 230, "g3sg1": 215, "scar20": 215, "deagle": 230,
    "revolver": 220, "glock": 240, "usp_silencer": 240, "hkp2000": 240, "p250": 240,
    "fiveseven": 240, "tec9": 240, "cz75a": 240, "elite": 240, "mp9": 240, "mac10": 240,
    "mp7": 220, "mp5sd": 235, "ump45": 230, "p90": 230, "bizon": 240, "nova": 220,
    "xm1014": 215, "mag7": 225, "sawedoff": 210, "m249": 195, "negev": 150,
}


def _sid(x) -> str | None:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return None
    s = str(x).split(".")[0]
    return s if s not in ("", "0", "nan", "None") else None


# demoparser2 gives [] for an event the demo lacks: a drill demo has no player_blind or round_end
# (coach.sessionreview's numbers were null for every drill demo, review 1797519465)
NO_EVENT = ["tick", "game_time", "user_steamid", "attacker_steamid", "user_team_num", "attacker_team_num", "weapon",
            "blind_duration", "total_rounds_played", "dmg_health", "health", "user_velocity_X", "user_velocity_Y",
            "steamid"]


def _live(df: pd.DataFrame | list) -> pd.DataFrame:
    if not isinstance(df, pd.DataFrame):
        return pd.DataFrame(columns=NO_EVENT)
    if "is_warmup_period" in df.columns:
        df = df[df["is_warmup_period"] != True]  # noqa: E712
    return df


def _spot(d, who: str) -> dict:
    g = lambda k: getattr(d, f"{who}_{k}", None)  # noqa: E731
    return {"x": round(float(g("X")), 1), "y": round(float(g("Y")), 1), "z": round(float(g("Z")), 1),
            "yaw": round(float(g("yaw")), 1), "pitch": round(float(g("pitch")), 1), "place": g("last_place_name")}


def lost_duels(my_deaths: pd.DataFrame, player: str) -> list[dict]:
    """My deaths to an enemy's gun: where I stood and looked, where the killer stood (coach.setups)."""
    out = []
    for d in my_deaths.itertuples():
        killer = _sid(getattr(d, "attacker_steamid", None))
        weapon = str(getattr(d, "weapon", "") or "")
        if not killer or killer == player or any(w in weapon for w in NON_GUNS) or weapon in UTILITY_WEAPONS:
            continue
        if getattr(d, "attacker_team_num", None) == getattr(d, "user_team_num", None):
            continue  # team kill
        try:
            me, enemy = _spot(d, "user"), _spot(d, "attacker")
        except (TypeError, ValueError):
            continue  # a position missing (NaN cast fine; None does not)
        if any(math.isnan(v) for s in (me, enemy) for k, v in s.items() if k != "place"):
            continue
        out.append({"round": int(d.total_rounds_played), "tick": int(d.tick), "weapon": weapon, "killer": killer,
                    "headshot": bool(getattr(d, "headshot", False)), "me": me, "enemy": enemy})
    return out


def analyze(demo: Path, player: str) -> dict:
    p = DemoParser(str(demo))
    header = p.parse_header()
    other = ["total_rounds_played", "is_warmup_period"]
    deaths = _live(p.parse_event("player_death", player=["team_num", "last_place_name", "X", "Y", "Z", "yaw", "pitch"], other=other))
    hurts = _live(p.parse_event("player_hurt", player=["team_num"], other=other))
    fires = _live(p.parse_event("weapon_fire", player=throws.FIRE_PROPS, other=other))
    blinds = _live(p.parse_event("player_blind", player=["team_num"], other=other))
    rounds_end = _live(p.parse_event("round_end", other=other))
    # grenade bursts and round starts; an event the demo lacks (decoys) is left out
    extra = {k: _live(v) for k, v in p.parse_events(throws.EVENTS + ["round_freeze_end"], other=other)}

    for df in (deaths, hurts, fires, blinds, *extra.values()):
        for c in ("attacker_steamid", "user_steamid", "assister_steamid"):
            if c in df.columns:
                df[c] = df[c].map(_sid)

    n_rounds = max(int(len(rounds_end)), 1)
    deaths = deaths.sort_values("tick").reset_index(drop=True)
    me_name = None
    for col, ncol in (("attacker_steamid", "attacker_name"), ("user_steamid", "user_name")):
        hit = deaths[deaths[col] == player]
        if len(hit):
            me_name = hit.iloc[0][ncol]
            break
    if me_name is None:
        raise SystemExit(f"player {player} not found in {demo.name}")

    # ---- kills / deaths / HS ----
    my_kills = deaths[(deaths.attacker_steamid == player) & (deaths.user_steamid != player)]
    my_kills = my_kills[my_kills.attacker_team_num != my_kills.user_team_num]
    my_deaths = deaths[deaths.user_steamid == player]
    assists = int((deaths.get("assister_steamid") == player).sum()) if "assister_steamid" in deaths else 0

    # ---- ADR (damage capped at victim's remaining health) ----
    hp: dict[tuple, int] = defaultdict(lambda: 100)
    dmg_total = util_dmg = 0
    for r in hurts.sort_values("tick").itertuples():
        key = (r.total_rounds_played, r.user_steamid)
        actual = min(int(r.dmg_health), hp[key])
        hp[key] = int(r.health)
        if r.attacker_steamid == player and r.attacker_team_num != r.user_team_num:
            dmg_total += actual
            if str(r.weapon) in UTILITY_WEAPONS:
                util_dmg += actual

    # ---- opening duels ----
    open_win = open_loss = 0
    opening_losses = []
    for _, g in deaths.groupby("total_rounds_played"):
        g = g[g.attacker_steamid.notna() & (g.attacker_steamid != g.user_steamid)]
        if not len(g):
            continue
        first = g.iloc[0]
        if first.attacker_steamid == player:
            open_win += 1
        elif first.user_steamid == player:
            open_loss += 1
            opening_losses.append(first)

    # ---- trades ----
    my_team_at = lambda tick: int(my_deaths.iloc[0].user_team_num) if len(my_deaths) else None  # noqa: E731
    traded_deaths, untraded = 0, []
    for d in my_deaths.itertuples():
        killer = d.attacker_steamid
        if not killer or killer == player:
            continue
        later = deaths[(deaths.tick > d.tick) & (deaths.tick <= d.tick + TRADE_WINDOW) & (deaths.user_steamid == killer)]
        later = later[later.attacker_team_num == d.user_team_num]
        if len(later):
            traded_deaths += 1
        else:
            untraded.append(d)
    trade_kills = 0
    for k in my_kills.itertuples():
        before = deaths[(deaths.tick < k.tick) & (deaths.tick >= k.tick - TRADE_WINDOW) & (deaths.attacker_steamid == k.user_steamid)]
        if len(before[before.user_team_num == k.attacker_team_num]):
            trade_kills += 1

    # ---- isolation at death (lurk vs with team) ----
    iso_flags: dict[int, float] = {}
    if len(my_deaths):
        ticks = sorted({int(t) - 1 for t in my_deaths.tick})
        pos = p.parse_ticks(["X", "Y", "team_num", "is_alive"], ticks=ticks)
        pos["steamid"] = pos["steamid"].map(_sid)
        for d in my_deaths.itertuples():
            snap = pos[pos.tick == int(d.tick) - 1]
            mates = snap[(snap.team_num == d.user_team_num) & (snap.steamid != player) & (snap.is_alive == True)]  # noqa: E712
            if len(mates):
                dist = ((mates.X - d.user_X) ** 2 + (mates.Y - d.user_Y) ** 2) ** 0.5
                iso_flags[int(d.tick)] = float(dist.min())
            else:
                iso_flags[int(d.tick)] = float("inf")
    isolated = [t for t, dist in iso_flags.items() if dist > ISOLATED_DIST]
    untraded_with_team = [d for d in untraded if iso_flags.get(int(d.tick), 0) <= ISOLATED_DIST]

    # ---- shooting while moving (counter-strafe) ----
    mf = fires[fires.user_steamid == player].sort_values("tick").copy()
    mf["w"] = mf.weapon.astype(str).str.replace("weapon_", "", regex=False)
    mf = mf[~mf.w.str.contains("|".join(NON_GUNS))]
    mf["speed"] = (mf.user_velocity_X ** 2 + mf.user_velocity_Y ** 2) ** 0.5
    # float: with no shot at all the empty limit column is text and the compare raises
    mf["moving"] = mf.speed > mf.w.map(lambda w: MAX_SPEED.get(w, 230) * MOVING_FRACTION).astype(float)
    mf["first"] = mf.tick.diff().fillna(10 ** 9) > FIRST_SHOT_GAP
    first_shots = mf[mf["first"]]

    # ---- flashes ----
    mb = blinds[(blinds.attacker_steamid == player) & (blinds.user_steamid != player)]
    enemies_flashed = int(((mb.user_team_num != mb.attacker_team_num) & (mb.blind_duration > 1.0)).sum())
    team_flashed = int(((mb.user_team_num == mb.attacker_team_num) & (mb.blind_duration > 1.0)).sum())

    def flag(d, why):
        return {"tick": int(d.tick) - 5 * TICKRATE, "round": int(d.total_rounds_played) + 1, "place": d.user_last_place_name,
                "killer_weapon": d.weapon, "why": why, "cmd": f"demo_gototick {int(d.tick) - 5 * TICKRATE}"}

    flagged = [flag(d, "untraded death next to team (nobody traded / bad spacing)") for d in untraded_with_team[:3]]
    flagged += [flag(d, "lost opening duel") for d in opening_losses[:2]]

    chances = trades.chances(p, deaths, player)
    found = throws.find(extra, fires, player)  # coach.nadedrill; with targets, coach.utildrill
    if ut := throws.util(found):
        pos = p.parse_ticks(throws.TICK_PROPS, ticks=sorted({throws.burst_tick(t) for t in ut}))
        pos["steamid"] = pos["steamid"].map(_sid)
        throws.targets(found, pos, blinds, hurts, player)

    k, dth = len(my_kills), len(my_deaths)
    duels = lost_duels(my_deaths, player)
    add_traces(p, duels, player, fires)  # the seconds before each one, to replay it
    return {
        "demo": demo.name, "map": header.get("map_name"), "player": player, "name": me_name,
        "rounds": n_rounds, "kills": k,
        # its length to the last round's end, for the week's game hours (the app's Today)
        "minutes": round(int(rounds_end.tick.max()) / TICKRATE / 60) if len(rounds_end) else 0, "deaths": dth, "assists": assists,
        "kd": round(k / max(dth, 1), 2),
        "adr": round(dmg_total / n_rounds, 1),
        "hs_pct": round(100 * my_kills.headshot.sum() / max(k, 1), 1),
        "opening_win": open_win, "opening_loss": open_loss,
        "opening_win_pct": round(100 * open_win / max(open_win + open_loss, 1), 1),
        "trade_kills": trade_kills,
        "deaths_traded_pct": round(100 * traded_deaths / max(dth, 1), 1),
        "untraded_deaths_with_team": len(untraded_with_team),
        "isolated_deaths": len(isolated),
        "shots": int(len(mf)), "moving_shots_pct": round(100 * mf.moving.mean(), 1) if len(mf) else None,
        "first_shots": int(len(first_shots)),
        "moving_first_shots_pct": round(100 * first_shots.moving.mean(), 1) if len(first_shots) else None,
        "util_dmg_per_round": round(util_dmg / n_rounds, 1),
        "enemies_flashed_per_round": round(enemies_flashed / n_rounds, 2),
        "team_flashes": team_flashed,
        "death_places": dict(Counter(my_deaths.user_last_place_name.dropna()).most_common(5)),
        "flagged_rounds": flagged,
        "lost_duels": duels,
        "kill_weapons": dict(Counter(str(w) for w in my_kills.weapon)),
        "first_shot_weapons": dict(Counter(first_shots.w)),
        "throws": found,
        "trade_chances": chances,  # coach.tradedrill
        "paths": roundpaths.paths(p, player, extra.get("round_freeze_end"), rounds_end),  # coach.timingsdrill
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("demo", type=Path)
    ap.add_argument("--player", default=None, help="SteamID64 (default: logged-in Steam account)")
    ap.add_argument("--save", action="store_true", help=f"write JSON into {MATCHES}")
    a = ap.parse_args()
    player = a.player or steamid64()
    if not player:
        raise SystemExit("no --player and no Steam login found")
    res = analyze(a.demo, player)
    if a.save:
        MATCHES.mkdir(parents=True, exist_ok=True)
        (MATCHES / (a.demo.stem + ".json")).write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()
