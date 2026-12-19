"""A match as a 2D replay for the app's map view: every player, every round.

From the demo (demoparser2), sampled every STEP ticks (4 a second) from each round's
freeze end to its end (coach.roundpaths.windows):

    {"v": 2, "map", "player": his steamid, "step_s": 0.25,
     "players": {steamid: {"name"}},
     "rounds": [{"round", "side": his side, "winner": "T"|"CT"|None, "len_s", "tick0": its freeze end's tick,
                 "teams": {steamid: "T"|"CT"},                         sides switch at the half
                 "pos": {steamid: [[x, y, z, yaw, hp] | null, ...]},  null = dead or absent
                 "kills": [{"t", "killer", "victim", "weapon", "hs", "k": [x, y], "v": [x, y]}],
                 "nades": [{"t", "kind", "by", "at": [x, y, z]}],     where each one burst
                 "bomb": [{"t", "what": "planted"|"defused"|"exploded", "at": [x, y]}]}]}

t counts seconds from the freeze end. Positions are whole units, yaw whole degrees.
build() writes reports/replays/<match id>.v2.json.gz once; load() serves it to the app. v2 added
"tick0", so a flag's demo tick finds its moment in the app's review; a v1 file gets built anew.
"""
from __future__ import annotations

import gzip
import json
import math
import re
from pathlib import Path

from coach import roundpaths
from coach.paths import DEMOS, REPORTS
from coach.throws import SIDES, TICKRATE

REPLAYS = REPORTS / "replays"
STEP = 16
FIELDS = ["X", "Y", "Z", "yaw", "health", "is_alive", "team_num"]
KINDS = {"smokegrenade_detonate": "smoke", "flashbang_detonate": "flash", "hegrenade_detonate": "he",
         "inferno_startburn": "fire", "decoy_detonate": "decoy"}
BOMB = {"bomb_planted": "planted", "bomb_defused": "defused", "bomb_exploded": "exploded"}
V = 2  # the format; a new one names a new file, so older ones get built again
ID = re.compile(r"^[A-Za-z0-9_.-]{1,80}$")


def _f(v: object) -> float | None:
    try:
        f = float(v)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    return None if math.isnan(f) else f


def _i(v: object) -> int | None:
    f = _f(v)
    return None if f is None else round(f)


def _sid(v: object) -> str:
    s = str(v or "")
    return s.removesuffix(".0") if s not in ("0", "None", "nan") else ""


def _rows(df) -> list[dict]:
    return [] if df is None or not len(df) else df.to_dict("records")


def _when(tick: int, wins: list[tuple[int, int, int]]) -> tuple[int, float] | None:
    """(index of the round window, seconds from its start) of a tick, None outside every round."""
    for i, (_, a, b) in enumerate(wins):
        if a <= tick <= b:
            return i, round((tick - a) / TICKRATE, 2)
    return None


def _pose(r: dict) -> list[int] | None:
    if not r.get("is_alive"):
        return None
    xyz = [_i(r.get(k)) for k in ("X", "Y", "Z")]
    if None in xyz:
        return None
    return [*xyz, _i(r.get("yaw")) or 0, _i(r.get("health")) or 0]  # type: ignore[list-item]


def frames(ticks: list[dict], wins: list[tuple[int, int, int]]) -> tuple[list[dict], list[dict], dict]:
    """Per round {steamid: [pose | None per sample]} and {steamid: side}; steamid -> {name}."""
    by_tick: dict[int, list[dict]] = {}
    who: dict[str, dict] = {}
    for r in ticks:
        sid = _sid(r.get("steamid"))
        if not sid:
            continue
        by_tick.setdefault(int(r["tick"]), []).append(r)
        who.setdefault(sid, {"name": str(r.get("name") or sid)})
    out, teams = [], []
    for _, a, b in wins:
        samples = list(range(a, b + 1, STEP))
        pos: dict[str, list] = {}
        side: dict[str, str] = {}
        for n, t in enumerate(samples):
            for r in by_tick.get(t, []):
                sid = _sid(r["steamid"])
                pos.setdefault(sid, [None] * len(samples))[n] = _pose(r)
                team = SIDES.get(_i(r.get("team_num")) or 0)
                if team and sid not in side:
                    side[sid] = team
        out.append(pos)
        teams.append(side)
    return out, teams, who


def events(evs: dict, wins: list[tuple[int, int, int]]) -> list[dict]:
    """Kills, nade bursts and bomb events, filed into their round."""
    out: list[dict] = [{"kills": [], "nades": [], "bomb": []} for _ in wins]
    for r in _rows(evs.get("player_death")):
        w = _when(int(r["tick"]), wins)
        k, v = [_i(r.get("attacker_X")), _i(r.get("attacker_Y"))], [_i(r.get("user_X")), _i(r.get("user_Y"))]
        if w is None or None in v:
            continue
        out[w[0]]["kills"].append({"t": w[1], "killer": _sid(r.get("attacker_steamid")),
                                   "victim": _sid(r.get("user_steamid")), "weapon": str(r.get("weapon") or ""),
                                   "hs": bool(r.get("headshot")), "k": None if None in k else k, "v": v})
    for ev, kind in KINDS.items():
        for r in _rows(evs.get(ev)):
            w, at = _when(int(r["tick"]), wins), [_i(r.get(c)) for c in ("x", "y", "z")]
            if w is not None and None not in at:
                out[w[0]]["nades"].append({"t": w[1], "kind": kind, "by": _sid(r.get("user_steamid")), "at": at})
    for ev, what in BOMB.items():
        for r in _rows(evs.get(ev)):
            w = _when(int(r["tick"]), wins)
            at = [_i(r.get("user_X")), _i(r.get("user_Y"))]
            if w is not None:
                out[w[0]]["bomb"].append({"t": w[1], "what": what, "at": None if None in at else at})
    for o in out:
        for v in o.values():
            v.sort(key=lambda e: e["t"])
    return out


def _winners(ends) -> dict[int, str | None]:
    """round_end tick -> 'T' / 'CT'."""
    return {int(r["tick"]): ({2: "T", 3: "CT"}.get(_i(r.get("winner")) or 0)
                             or ({"T": "T", "CT": "CT"}.get(str(r.get("winner"))))) for r in _rows(ends)}


def from_parser(p, player: str, map_name: str) -> dict:
    other = ["total_rounds_played", "is_warmup_period"]
    evs = dict(p.parse_events(["round_freeze_end", "round_end", *KINDS], other=other))
    for ev in ("player_death", *BOMB):  # these need where the player stood
        try:
            evs[ev] = p.parse_event(ev, player=["X", "Y"], other=other)
        except Exception:  # noqa: BLE001 - demoparser2 raises a bare Exception for an event the demo lacks
            evs[ev] = None
    for k, df in evs.items():
        if df is not None and len(df) and "is_warmup_period" in df.columns:
            evs[k] = df[~df["is_warmup_period"].astype(bool)]
    wins = roundpaths.windows(evs.get("round_freeze_end"), evs.get("round_end"))
    ticks = sorted({t for _, a, b in wins for t in range(a, b + 1, STEP)})
    pos, teams, who = frames(_rows(p.parse_ticks(FIELDS, ticks=ticks)) if ticks else [], wins)
    ev, win = events(evs, wins), _winners(evs.get("round_end"))
    rounds = []
    for i, (rnd, a, b) in enumerate(wins):
        rounds.append({"round": rnd, "side": teams[i].get(player), "teams": teams[i],
                       "winner": next((w for t, w in win.items() if a <= t <= b + TICKRATE), None),
                       "len_s": round((b - a) / TICKRATE, 2), "tick0": a, "pos": pos[i], **ev[i]})
    return {"v": V, "map": map_name, "player": player, "step_s": STEP / TICKRATE, "players": who, "rounds": rounds}


def path(match_id: str) -> Path | None:
    return REPLAYS / f"{match_id}.v{V}.json.gz" if ID.match(match_id) else None


def build(match_id: str, match: dict) -> Path | None:
    """reports/replays/<id>.v2.json.gz from the match's demo; None without the demo."""
    out, demo = path(match_id), DEMOS / str(match.get("demo") or "")
    if out is None or not match.get("demo") or not demo.is_file():
        return None
    from demoparser2 import DemoParser

    r = from_parser(DemoParser(str(demo)), str(match.get("player") or ""), str(match.get("map") or ""))
    REPLAYS.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp")
    tmp.write_bytes(gzip.compress(json.dumps(r, separators=(",", ":")).encode(), 6))
    tmp.replace(out)
    return out


def load(match_id: str, match: dict | None) -> bytes | None:
    """The gzipped replay, built on first ask; None when it cannot be built."""
    f = path(match_id)
    if f is None:
        return None
    if not f.is_file() and (match is None or build(match_id, match) is None):
        return None
    return f.read_bytes()
