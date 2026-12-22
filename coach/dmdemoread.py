"""Rule deathmatch: each map's POV demo (coach.dmdemo) read after the session, into its map of
rules["maps"] (review 1797584299: a "release" by key timing could not be shown to be moving, nor
the deaths he took with his crosshair on a wall be picked out).

coach.sessionreview calls attach() before it gathers the session. collect() waits (up to WAIT_S)
for the session's cs2coach_dm_*.dem in his CS2's game/csgo to stop changing and moves them to
demos/drills/ (coach.drilldemo then finds them for the review's "demo"). read() takes his first
shots from the demo's weapon_fire (a gun, no shot of his in the 0.5 s before: coach.analyze's
first shot), and for each:

  speed     u/s at the shot; moving: over 34 % of the gun's top speed (coach.analyze)
  ad_ms     ms since his A/D keys last changed (the demo's LEFT/RIGHT buttons)
  pitch_err degrees his crosshair was off the nearest enemy's head in height (positive: under it),
            the enemy alive and nearest to his crosshair within VIEW_DEG (one he has spotted first)
  died      he died within FIGHT_S of it, before his next first shot
  key       the key log's class of the same first shot (coach.inputs), within MATCH_S

A demo's game time is put on the unix clock by its name's time (its start), then by his kills
(the demo's against GSI's kills_t, within KILL_S). Each map gets "demo": {"files", "first_shots",
"moving_pct", "release_moving": [moving, of key-log releases], "strip_off" [the strip's ✓ (any shot it did not call moving) that were
moving at the demo's speed, its ✗ moving that were not, of shots with a key class: coach.dmlast, the score's since
review 1797840757], "key_off" [the same for the key-only rule the score had before: coach.inputs, FAST_RELEASE_MS], "pitch_err_med" (|deg|), "deaths",
"wall_deaths" (died with |pitch_err| >= WALL_DEG), "cols", "shots": a row per first shot}, and the
session's line in data/history.jsonl is written again with it (coach.history.rewrite, under its lock).
"""
from __future__ import annotations

import math
import shutil
import statistics
import time
from collections.abc import Callable
from pathlib import Path

from coach import analyze, dmdemo, dmlast, drilldemo, history, recording, xhairreplay

LEAD_S = 5.0       # of keys before the session, for the speed the strip replays from them
WAIT_S = 60.0      # for the last demo to be written out (the session's end pressed `stop`)
POLL_S = 2.0
VIEW_DEG = 30.0    # an enemy this far off his crosshair is not the one he shot at
WALL_DEG = 3.0     # a death with his crosshair this far above or under the head: on a wall
FIGHT_S = 2.0
MATCH_S = 0.25
KILL_S = 3.0
COLS = ("t", "speed", "moving", "ad_ms", "pitch_err", "died", "key")


def _mine(d: Path | None, lo: float, hi: float) -> list[tuple[float, Path]]:
    out = []
    for f in sorted(d.glob(dmdemo.NAME + "*.dem")) if d and d.is_dir() else []:
        t = drilldemo._when(f)
        if t is not None and lo <= t <= hi:
            out.append((t, f))
    return out


def collect(rec: dict, wait: float = WAIT_S, now: Callable[[], float] = time.time,
            sleep: Callable[[float], None] = time.sleep) -> list[tuple[float, Path]]:
    """The session's demos (time of their name, file), in time order (module doc)."""
    lo, hi, src = rec["started"] - 120, rec["ended"] + 5, dmdemo.folder()
    end = now() + wait
    while now() < end and any(now() - f.stat().st_mtime < recording.SETTLE_S for _, f in _mine(src, lo, hi)):
        sleep(POLL_S)
    out = _mine(recording.DRILL_DEMOS, lo, hi)
    for t, f in _mine(src, lo, hi):
        if now() - f.stat().st_mtime >= recording.SETTLE_S:
            recording.DRILL_DEMOS.mkdir(parents=True, exist_ok=True)
            out.append((t, Path(shutil.move(str(f), recording.DRILL_DEMOS / f.name))))
    return sorted(out)


def _rows(df) -> list[dict]:
    return analyze._live(df).to_dict("records")


def read(demo: Path, me: str) -> dict | None:
    """{"start": its first game time, "kills": his kills' game times, "shots": a row per first
    shot (module doc, "gt" its game time, no "key")}; None if the demo can't be read."""
    from demoparser2 import DemoParser
    try:
        p = DemoParser(str(demo))
        fires = _rows(p.parse_event("weapon_fire", player=["X", "Y", "Z", "pitch", "yaw", "velocity_X", "velocity_Y"],
                                    other=["game_time"]))
        deaths = _rows(p.parse_event("player_death", other=["game_time"]))
        keys = p.parse_ticks(["LEFT", "RIGHT", "game_time"], players=[int(me)]).to_dict("records")
        guns = [f for f in fires if analyze._sid(f.get("user_steamid")) == me
                and not any(n in str(f.get("weapon")) for n in analyze.NON_GUNS)]
        guns.sort(key=lambda f: f["tick"])
        first = [f for i, f in enumerate(guns) if not i or f["tick"] - guns[i - 1]["tick"] > analyze.FIRST_SHOT_GAP]
        pos = p.parse_ticks(["X", "Y", "Z", "is_alive", "approximate_spotted_by"],
                            ticks=sorted({f["tick"] for f in first})).to_dict("records") if first else []
    except KeyboardInterrupt:
        raise
    except BaseException:  # noqa: BLE001  (as in recording.readable)
        return None
    keys.sort(key=lambda k: k["tick"])
    flips = [k["game_time"] for i, k in enumerate(keys)
             if i and (k["LEFT"], k["RIGHT"]) != (keys[i - 1]["LEFT"], keys[i - 1]["RIGHT"])]
    died = sorted(d["game_time"] for d in deaths if analyze._sid(d.get("user_steamid")) == me)
    shots = []
    for i, f in enumerate(first):
        nxt = first[i + 1]["game_time"] if i + 1 < len(first) else math.inf
        gt, spd = f["game_time"], math.hypot(f["user_velocity_X"], f["user_velocity_Y"])
        flip = max((x for x in flips if x <= gt), default=None)
        top = analyze.MAX_SPEED.get(str(f["weapon"]).removeprefix("weapon_"), 230)
        shots.append({"gt": gt, "speed": round(spd), "moving": spd > top * analyze.MOVING_FRACTION,
                      "ad_ms": round(1000 * (gt - flip)) if flip is not None else None,
                      "pitch_err": pitch_err(f, [r for r in pos if r["tick"] == f["tick"]], me),
                      "died": any(gt <= d <= min(gt + FIGHT_S, nxt) for d in died)})
    return {"start": min([k["game_time"] for k in keys] + [f["game_time"] for f in fires], default=0.0),
            "kills": [d["game_time"] for d in deaths if analyze._sid(d.get("attacker_steamid")) == me
                      and analyze._sid(d.get("user_steamid")) != me], "shots": shots}


def pitch_err(shot: dict, others: list[dict], me: str) -> float | None:
    """His crosshair's height off the head of the enemy nearest to it (module doc), or None."""
    eye = [shot[f"user_{k}"] for k in ("X", "Y", "Z", "yaw", "pitch")]
    near = []
    for o in others:
        if analyze._sid(o.get("steamid")) == me or not o.get("is_alive"):
            continue
        deg = xhairreplay.off_deg(eye, [o["X"], o["Y"], o["Z"]])
        if deg <= VIEW_DEG:
            seen = int(me) in [int(x) for x in o.get("approximate_spotted_by") or []]
            near.append((not seen, deg, o))
    if not near:
        return None
    o = min(near, key=lambda n: n[:2])[2]
    return round(eye[4] - xhairreplay.aim(eye, [o["X"], o["Y"], o["Z"]])[1], 1)


def offset(t: float, got: dict, kills_t: list[float]) -> float:
    """Demo game time -> unix time: its name's time at its start, moved onto GSI's kills."""
    off = t - got["start"]
    diffs = [min((k - (g + off) for k in kills_t), key=abs) for g in got["kills"] if kills_t]
    diffs = [d for d in diffs if abs(d) <= KILL_S]
    return off + statistics.median(diffs) if diffs else off


def summary(files: list[str], rows: list[dict]) -> dict:
    """A map's "demo" (module doc)."""
    n, rel = len(rows), [r for r in rows if r["key"] == "release"]
    errs = [abs(r["pitch_err"]) for r in rows if r["pitch_err"] is not None]
    return {"files": files, "first_shots": n,
            "moving_pct": round(100 * sum(r["moving"] for r in rows) / n, 1) if n else None,
            "release_moving": [sum(r["moving"] for r in rel), len(rel)],
            # the strip's marks (coach.dmlast) against the demo's speed: [✓ shots that were moving, ✗ "moving" shots that were not, key-log shots]
            "strip_off": [sum(r["moving"] for r in rows if r["key"] not in (None, "moving")),
                          sum(not r["moving"] for r in rows if r["key"] == "moving"), sum(bool(r["key"]) for r in rows)],
            "key_off": [sum(r["moving"] for r in rows if r.get("old") not in (None, "moving")),
                        sum(not r["moving"] for r in rows if r.get("old") == "moving"), sum(bool(r.get("old")) for r in rows)],
            "pitch_err_med": round(statistics.median(errs), 1) if errs else None,
            "deaths": sum(r["died"] for r in rows),
            "wall_deaths": sum(r["died"] and r["pitch_err"] is not None and abs(r["pitch_err"]) >= WALL_DEG for r in rows),
            "cols": list(COLS), "shots": [[r[c] for c in COLS] for r in rows]}


def attach(rec: dict, logs: list[Path], wait: float = WAIT_S) -> int:
    """Each map's "demo" into the DM session `rec` (and its history line); how many demos were read."""
    ev = rec.get("evidence") or {}
    maps = (ev.get("rules") or {}).get("maps") or []
    if rec.get("drill") != "dm" or not maps:
        return 0
    demos = collect(rec, wait)
    if not demos:
        return 0
    from coach import ingest, inputs
    me, wins = str(ingest.steamid64()), [tuple(w) for w in ev.get("wins") or []]
    firsts = dmlast.replay(inputs.input_events(logs, min((w[0] for w in wins), default=0) - LEAD_S, max((w[1] for w in wins), default=0)))
    olds: list[tuple[float, str]] = []  # the key-only rule's classes, for "key_off"
    inputs.analyze_log_window(logs, wins, olds, inputs.FAST_RELEASE_MS)
    got: dict[int, tuple[list[str], list[dict]]] = {}
    for t, f in demos:
        i = max((i for i, m in enumerate(maps) if m["start"] <= t + dmdemo.OPEN_S), default=None)
        g = read(f, me) if i is not None and t <= maps[i]["end"] else None
        if g is None:
            continue
        off = offset(t, g, ev.get("kills_t") or [])
        for r in g["shots"]:
            r["t"] = round(r.pop("gt") + off, 2)
            r["key"], r["old"] = (min(((abs(u - r["t"]), c) for u, c in fs if abs(u - r["t"]) <= MATCH_S), default=(0, None))[1] for fs in (firsts, olds))
        files, rows = got.setdefault(i, ([], []))
        files.append(f.name)
        rows += g["shots"]
    for i, (files, rows) in got.items():
        maps[i]["demo"] = summary(files, rows)
    if got:
        history.rewrite(rec)  # under history's lock: no line appended meanwhile is lost
    return sum(len(f) for f, _ in got.values())
