"""Timings drill on our own server: from his spawn to where he dies, at full speed.

coach.analyze keeps where kuhy went each round (coach.roundpaths: his spawn, the first
entry into each place, a 1 Hz trail). A route is one of his death places (the report's
death_places, most deaths first) from one side's spawn: of the rounds on that side
that reached the place, the one with the shortest walk. It starts at that round's
spawn pose and ends where he entered the place (the target, RADIUS around it).

    par_s    the walked distance at RUN_SPEED: the fastest he could have been there
    match_s  his fastest real arrival in the matches (rounds start at freeze end)
    tol_s    how close to par a run must be to be "on pace"
    path     [[t, x, y, z, yaw, 0], ...] his trail, retimed to arrive at par_s (the
             self-test's bot is moved along it with DrillCore's Path16)

A round whose walk to the place is over MAX_DETOUR times the straight line (kuhy's real dust2
routes: CT spawn to Under A, 518 u away, "walked" 6021 u, par 24 s; T spawn to Mid Doors 3.1x, par 38 s)
wandered: its par is slack no run can miss (the straight run takes 2 s), so a run counts as "on
pace" with no recall. Such a round is no route; another round's shorter walk may be.

Nothing here is a hard-coded spawn or site position: every number is where he was in
a demo, so a route can be checked against the demo it came from.

The TimingsDrill plugin freezes him at the spawn pose, counts 3-2-1, and times him
until his place is the target place or he is within the radius. Rows in
csgo/timingsdrill/results.jsonl:

    {"t", "session", "map", "route", "label", "place", "secs", "par_s", "ok",
     "result": "on pace|slow|timeout|no_move", "move": ["WALK/WALK", "WALK/WALK"], "walk_u",
     "hud_lines": 1, "hud_result": "ON PACE 4.1s"}   (coach.timingsbig: one big sentence on the HUD)
    {"t", "session", "map", "event": "complete|timeup|afk", "runs", "routes"}

"no_move": he was still within 50 u of the spawn pose 3 s into the run (frozen or away);
no run, it starts over. Two in a row end the session: "afk" (review 1797511349).
"move": his pawn's MoveType/m_nActualMoveType on the run's first tick and 0.5 s in, "walk_u"
how far from the spawn he was 0.5 s in: anything but WALK there is a freeze that never came off.

score() gives timings_recalled: the routes he ran on pace (at most par_s + tol_s).
gate(): a session counts only with an arrival (on pace or slow) per PER_ARRIVAL routes he ran;
all timeouts is "no arrivals" (review 1797511349: 18 timeouts, he never moved, yet verified).
No on-map minutes gate on top: one lap is shorter than the drill's minutes (kuhy's ~100 %
session, 5 min on the map, counted; kuhy, 2026-12-17: "Finished ~100% success").
That measures routes on pace more than recall. True recall (he calls the time in chat
before the run, scored on |call - run| <= 1 s) would need a new metric.

    python -m coach.timingsdrill          # write data/timings/timings_<map>.json
"""
from __future__ import annotations

import json
import math
from collections import Counter
from pathlib import Path

from coach import setups, timingsbig
from coach.keyscfg import keys_cfg
from coach.paths import ROOT
from coach.peekreplay import pretty
from coach.xhairreplay import TEST_MAP, test_spots

OUT = ROOT / "data" / "timings"
CLIENT_CFG = "cs2coach_timings"
RUN_SPEED = 250.0          # units/s: running with the knife or a pistol
RADIUS = 200.0
MIN_LEN = 500              # units (2 s running): a place this near his spawn is no route
MAX_DETOUR = 2.8           # a walk longer than this many times the straight line to the place is a wander
COUNTDOWN = 3
PER_ARRIVAL = 3            # routes he ran per arrival a session needs (gate())
ARRIVED = ("on pace", "slow")


def walk(trail: list[list[float]], t_end: float, target: list[float], par: float) -> list[list[float]]:
    """His trail up to t_end, then the target, retimed by distance to arrive at `par`."""
    pts = [p[1:4] for p in trail if p[0] < t_end] + [list(target)]
    cum = [0.0]
    for a, b in zip(pts, pts[1:]):
        cum.append(cum[-1] + math.dist(a, b))
    total = cum[-1] or 1.0
    out = []
    for i, p in enumerate(pts):
        a, b = (pts[i], pts[i + 1]) if i + 1 < len(pts) else (pts[i - 1] if i else p, p)
        yaw = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
        out.append([round(cum[i] / total * par, 2), *p, round(yaw, 1), 0.0])
    return out


def route(mp: str, side: str, place: str, rounds: list[dict]) -> dict | None:
    hits = []
    for r in rounds:
        e = next((p for p in r.get("places") or [] if p[0] == place), None) if r.get("side") == side else None
        if e and e[2] >= MIN_LEN and e[2] <= MAX_DETOUR * math.dist(r["spawn"][:2], e[3:5]):
            hits.append((e, r))
    if not hits:
        return None
    (_, t_s, dist, x, y, z), r = min(hits, key=lambda h: h[0][2])
    par = round(dist / RUN_SPEED, 2)
    x0, y0, z0, yaw, pitch = r["spawn"]
    return {"map": mp, "side": side, "place": place, "label": f"{side} spawn to {pretty(place)}",
            "round": r["round"], "start": {"pos": [x0, y0, z0], "ang": [pitch, yaw]}, "target": [x, y, z],
            "radius": RADIUS, "path_len": dist, "par_s": par, "match_s": min(h[0][1] for h in hits),
            "tol_s": max(1.0, round(0.1 * par, 2)), "path": walk(r.get("trail") or [], t_s, [x, y, z], par)}


def routes(matches: list[dict]) -> dict[str, list[dict]]:
    """map -> routes, the place he died most first (T then CT)."""
    deaths: dict[str, Counter] = {}
    rounds: dict[str, list[dict]] = {}
    for m in matches:
        if mp := m.get("map"):
            deaths.setdefault(mp, Counter()).update(m.get("death_places") or {})
            rounds.setdefault(mp, []).extend(m.get("paths") or [])
    out: dict[str, list[dict]] = {}
    for mp, c in deaths.items():
        rs = [r for place, _ in c.most_common() for side in ("T", "CT") if (r := route(mp, side, place, rounds[mp]))]
        if rs:
            out[mp] = rs
    return out


def spot_file(mp: str, folder: Path = OUT) -> Path:
    return folder / f"timings_{mp}.json"


def write(matches: list[dict] | None = None, out: Path = OUT) -> list[Path]:
    """data/timings/timings_<map>.json for every map with round paths."""
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for mp, rs in routes(setups.load_matches() if matches is None else matches).items():
        f = spot_file(mp, out)
        f.write_text(json.dumps(rs, separators=(",", ":")))
        written.append(f)
    (out / f"{CLIENT_CFG}.cfg").write_text(client_cfg())
    return written


def client_cfg() -> str:
    return keys_cfg("timings", "timingsdrill", "timing", "this run again")


def maps(candidates: list[str], folder: Path = OUT) -> list[str]:
    """Those of `candidates` that have routes."""
    return [m for m in candidates if spot_file(m, folder).exists()]


def session(mp: str, folder: Path = OUT, laps: int = 1, per_route: int = 2, countdown: int = COUNTDOWN,
            still: int = 0, start_spot: int = 0) -> dict:
    """The drill part of the plugin's session.json: `per_route` runs a route a lap. `still`
    (self-test): the bot stands still once before each of its first `still` runs. `start_spot`
    (coach.history.resume) is ignored: its rows name a "route", no "spot", and the drill is off his plan (f3de70a)."""
    return {"laps": laps, "per_route": per_route, "countdown": countdown, "test_still": still,
            "routes": json.loads(spot_file(mp, folder).read_text())}


def score(rs: list[dict], wins: list[tuple[float, float]] | None = None, slack: float = 5.0) -> dict:
    """Routes run on pace, the share of runs on pace, and his best time per route. A no_move
    row is no run; "no_move" counts them."""
    def inside(r: dict) -> bool:
        return wins is None or any(a - slack <= r.get("t", 0) <= b + slack for a, b in wins)
    still = [r for r in rs if r.get("result") == "no_move" and inside(r)]
    runs = [r for r in rs if "ok" in r and r.get("result") != "no_move" and inside(r)]
    ends = [r for r in rs if r.get("event") in ("complete", "timeup", "afk")]
    end = ends[-1] if ends else {}
    best: dict[str, float] = {}
    for r in runs:
        if r.get("result") != "timeout" and isinstance(r.get("secs"), (int, float)):
            k = r.get("label") or str(r.get("route"))
            best[k] = min(best.get(k, r["secs"]), r["secs"])
    ok = [r for r in runs if r["ok"]]
    ran = {r.get("route") for r in runs}
    return {
        "runs": len(runs), "on_pace": len(ok), "no_move": len(still),
        "arrivals": sum(r.get("result") in ARRIVED for r in runs), "need_arrivals": max(1, math.ceil(len(ran) / PER_ARRIVAL)),
        "on_pace_pct": round(100 * len(ok) / len(runs), 1) if runs else None,
        "timings_recalled": len({r.get("route") for r in ok}) if runs or end else None,
        "best": best,
        "complete": end.get("event") == "complete", "ended": end.get("event"), "ended_t": end.get("t"),
    }


def gate(g: dict) -> str | None:
    """Why a session can't count (score()'s `g`), None if it can: no arrival at all, or fewer
    than one per PER_ARRIVAL routes he ran."""
    if not g["arrivals"]:
        return "no arrivals"
    if g["arrivals"] < g["need_arrivals"]:
        return f"{g['arrivals']} arrivals, need {g['need_arrivals']} (1 per {PER_ARRIVAL} routes)"
    return None


# ---- the headless self-test (coach.serverdrills.SelfTest, tools/peekserver/e2e.py)

def test_stage(tmp: Path, n: int) -> dict:
    """The `n` shortest routes of TEST_MAP into tmp/timings/; one run each, one lap. The
    plugin moves the bot playing him along each route's path, at par (pushed for its first
    0.5 s, so it walks only if the freeze came off), but the first run starts with the bot
    standing still once (a no_move, then the run again)."""
    rs = sorted(test_spots(spot_file(TEST_MAP), routes), key=lambda r: r["par_s"])[:n]
    (tmp / "timings").mkdir(exist_ok=True)
    spot_file(TEST_MAP, tmp / "timings").write_text(json.dumps(rs))
    return {"folder": tmp / "timings", "laps": 1, "per_route": 1, "still": 1}


WALK = "WALK/WALK"
PUSH_U = 30.0              # the pushed bot is ~100 u out by 0.5 s; a frozen one stays at 0


def test_checks(reps: list[dict]) -> list[tuple[str, bool]]:
    runs = [r for r in reps if "ok" in r and r.get("result") != "no_move"]
    tried = [r for r in reps if "ok" in r]
    return [("unfrozen: MoveType WALK on the first run tick and 0.5 s in",
             bool(tried) and all(r.get("move") == [WALK, WALK] for r in tried)),
            ("the pushed bot walked out of its spawn in 0.5 s", bool(runs) and all(r.get("walk_u", 0) >= PUSH_U for r in runs)),
            ("a run reached its place on pace", any(r["ok"] for r in runs)),
            ("standing still paused the run (no_move), no timeout",
             any(r.get("result") == "no_move" for r in reps) and all(r.get("result") != "timeout" for r in reps)),
            ("every run was timed", bool(runs) and all(isinstance(r.get("secs"), (int, float)) for r in runs)), *timingsbig.checks(reps)]


def main() -> None:
    for f in write():
        print(f)


if __name__ == "__main__":
    main()
