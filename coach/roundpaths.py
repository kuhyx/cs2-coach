"""Where kuhy went each round, from the demo: his spawn, the places he passed, a 1 Hz trail.

Each round is sampled from its `round_freeze_end` to the next `round_end` (at most
CAP_S, never into the next round) every STEP ticks, in one parse_ticks call:

    {"round", "side": "T"|"CT"|None, "spawn": [x, y, z, yaw, pitch],
     "places": [[place, t_s, dist_u, x, y, z], ...],   the first entry of each place
     "trail": [[t_s, x, y, z], ...],                    1 a second while alive
     "alive_s", "died"}

t_s counts from the freeze end; dist_u is the distance he had walked by then.
coach.timingsdrill turns them into timing routes.
"""
from __future__ import annotations

import math

from coach.throws import SIDES, TICKRATE, _num

STEP = 16                   # 4 samples a second
TRAIL_EVERY = TICKRATE // STEP
CAP_S = 115
FIELDS = ["X", "Y", "Z", "yaw", "pitch", "last_place_name", "is_alive", "team_num"]


def windows(freeze, ends) -> list[tuple[int, int, int]]:
    """(round, first tick, last tick) of each live round."""
    if freeze is None or not len(freeze):
        return []
    fz = sorted((int(t), int(r)) for t, r in zip(freeze.tick, freeze.total_rounds_played))
    stops = sorted(int(t) for t in ends.tick) if ends is not None and len(ends) else []
    out = []
    for i, (start, rnd) in enumerate(fz):
        end = start + CAP_S * TICKRATE
        end = min([end] + [e for e in stops if e > start][:1] + [t - 1 for t, _ in fz[i + 1:i + 2]])
        out.append((rnd, start, end))
    return out


def _round(rnd: int, start: int, samples: list) -> dict | None:
    alive = []
    for r in samples:
        if r.get("is_alive") != True:  # noqa: E712 - NaN or False: dead
            break
        alive.append(r)
    if not alive:
        return None
    first = alive[0]
    team = _num(first.get("team_num"))
    dist, prev, seen, places, trail = 0.0, None, set(), [], []
    for i, r in enumerate(alive):
        t = round((int(r["tick"]) - start) / TICKRATE, 2)
        p = [_num(r.get(k)) for k in ("X", "Y", "Z")]
        if prev:
            dist += math.dist(prev, p)
        prev = p
        place = r.get("last_place_name")
        if isinstance(place, str) and place and place not in seen:
            seen.add(place)
            places.append([place, t, round(dist), *p])
        if i % TRAIL_EVERY == 0:
            trail.append([t, *p])
    return {"round": rnd, "side": SIDES.get(int(team)) if team else None,
            "spawn": [_num(first.get(k)) for k in ("X", "Y", "Z", "yaw", "pitch")],
            "places": places, "trail": trail,
            "alive_s": round((int(alive[-1]["tick"]) - start) / TICKRATE, 2), "died": len(alive) < len(samples)}


def paths(parser, player: str, freeze, ends) -> list[dict]:
    """His rounds (see the module doc); [] when the demo has no freeze ends."""
    wins = windows(freeze, ends)
    if not wins:
        return []
    ticks = sorted({t for _, a, b in wins for t in range(a, b + 1, STEP)})
    df = parser.parse_ticks(FIELDS, players=[int(player)], ticks=ticks)
    if df is None or not len(df):
        return []
    df = df[df["steamid"].astype(str) == str(player)]
    rows = {int(r["tick"]): r for r in df.to_dict("records")
            if None not in (_num(r.get("X")), _num(r.get("Y")), _num(r.get("Z")))}
    out = []
    for rnd, a, b in wins:
        r = _round(rnd, a, [rows[t] for t in range(a, b + 1, STEP) if t in rows])
        if r:
            out.append(r)
    return out
