"""Counter-strafe flow: A-D and stop dead on the cue, no shooting, no bots (plugins/StrafeFlow).

kuhy, 2026-12-17: "make a VERY MINIMALISTIC just moving A/D drill ... JUST MOVEMENT NO SHOOTING,
or 'flow of counter strafe' to see how long I can keep it up". The plugin cues A or D, then STOP;
a stop is clean when he is under the gun's accurate speed (strafedrill.limit) within the level's
time (normal 0.15 s) and stays under it. Plugin rows in csgo/strafeflow/results.jsonl:

    {"t", "session", "map", "stop", "dir": "A|D", "result": "clean|slow|overshoot|late|no_move",
     "clean", "stop_ms": int|null, "cue_speed", "peak", "limit", "streak", "best": the session's,
     "shots": his attack presses so far, "dry": he had nothing to shoot (rifle empty, no knife),
     "level": 0-2, "name": LEVELS[level], "level_best": his all-time best streak at the level,
     "gap_ms": from the last judgement to this cue (null: the first since the begin; ~0 in chain),
     "sounds": how many of its two cues' sounds the engine played (2: the run beep and the STOP beep)}
    {"t", "session", "map", "event": "level", "level", "name", "stop", "level_best"}   up a level
    {"t", "session", "map", "event": "shot", "shot", "phase": "rest|move|stop", "weapon", "ammo"}
                 an attack press (review 1797520644: he fired in a no-shooting drill; now his
                 rifle is empty, his knife gone, and the HUD flashes "NO SHOOTING: A/D only")
    {"t", "session", "map", "event": "complete|timeup", "stops", "clean", "best", "trend_ms"}
    {"t", "session", "map", "event": "ready"}   first, once it loads with the session (coach.pluginready)

score() gives clean_pct (the drill metric), best_streak (his flow) and shots (presses).

Harder once he's consistent (review 1797520644; plugins/StrafeFlow/StrafeFlow.Level.cs): levels
normal (0.15 s, 0.5-1.2 s runs, 0.7 s rest), fast (0.12 s, 0.3-0.8 s runs at speed) and chain (fast
with no rest, each cue the other way, a jiggle). Up one when his last UP_STOPS stops at a level are
>= 80 % clean. session() starts him on his last level with his all-time best streak per level
(standing(), from the plugin's past rows). clean_pct stays on the 0.15 s standard (a fast "slow"
stop under 0.15 s counts) so a level up never sinks the gate; score() adds his top level and the
best streak per level name.

Scored by stops, not minutes (review 1797520644: need_min 4.0 of 5 for a warm-up, so one slow
launch failed it): a session is SESSION_STOPS judged stops, the plugin says complete after the
last one and the coach logs it then. gate(): fewer judged stops never count, whatever the minutes.
The plugin's clock (its minutes, a cap) runs from his first cue, not from the launch.

Sound cues as well as text (review 1797520644: reading the center text adds reaction time to
stop_ms; plugins/StrafeFlow/StrafeFlow.Cues.cs): a beep on each cue, the HUD drawn on the cue's own
tick, the last stop's ms in color, and on the end screen his ms to stop per TREND_EVERY stops
(trend_ms(): the plugin's end row and score() give the same).
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from coach.analyze import MAX_SPEED
from coach.strafedrill import limit
from coach.xhairscore import median

TEST_MAP = "de_dust2"
WEAPON = "weapon_ak47"
TEST_STOPS = 18       # room for both level ups (the bot sometimes sticks: a no_move cue)
SESSION_STOPS = 40   # a session: this many judged stops, then complete
MIN_STOPS = SESSION_STOPS  # stops before clean_pct counts (unless the session ended)
LEVELS = ("normal", "fast", "chain")
UP_STOPS = 20        # up a level: his last this many stops at a level >= 80 % clean
STANDARD_MS = 150    # clean_pct's stop time, whatever the level
TREND_EVERY = 10     # the end screen's trend: the median ms to stop of each this many stops
CLIENT_CFG = None    # nothing to bind: A and D are his own keys


def maps(candidates: list[str]) -> list[str]:
    """Any map: he only needs room to strafe where he spawns."""
    return list(candidates)


def past_rows() -> list[dict]:
    """The plugin's rows so far (its results.jsonl keeps every session's)."""
    from coach import serverdrills   # serverdrills imports this module
    try:
        lines = (serverdrills.folder("flow") / "results.jsonl").read_text().splitlines()
    except OSError:
        return []
    out = []
    for ln in lines:
        try:
            r = json.loads(ln)
        except ValueError:
            continue
        if isinstance(r, dict):
            out.append(r)
    return out


def level_of(r: dict) -> int:
    """A row's level (rows from before the levels: normal)."""
    lv = r.get("level")
    return min(max(lv, 0), len(LEVELS) - 1) if isinstance(lv, int) else 0


def standing(rs: list[dict]) -> tuple[int, list[int]]:
    """His level now (his last stop's, or the last level up) and his best streak per level."""
    level, bests = 0, [0] * len(LEVELS)
    for r in rs:
        if "result" in r or r.get("event") == "level":
            level = level_of(r)
        if "result" in r and isinstance(r.get("streak"), int):
            bests[level] = max(bests[level], r["streak"])
    return level, bests


def session(mp: str, stops: int = SESSION_STOPS, weapon: str = WEAPON, level: int | None = None,
            bests: list[int] | None = None, up: int = UP_STOPS) -> dict:
    """The drill part of session.json. `stops`: complete after this many (0: when time is up).
    `level`, `bests`: his own from the past rows unless given (the self-test's)."""
    if level is None or bests is None:
        was, best = standing(past_rows())
        level, bests = was if level is None else level, best if bests is None else bests
    return {"weapon": weapon, "limit": limit(weapon),
            "top": MAX_SPEED.get(weapon.removeprefix("weapon_"), 230), "stops": stops,
            "level": level, "bests": list(bests), "up": up}


def standard(r: dict) -> bool:
    """Clean on the 0.15 s standard: clean, or a fast/chain "slow" stop within STANDARD_MS."""
    ms = r.get("stop_ms")
    return bool(r.get("clean")) or (r.get("result") == "slow" and isinstance(ms, (int, float)) and ms <= STANDARD_MS)


def score(rs: list[dict], wins: list[tuple[float, float]] | None = None, slack: float = 5.0) -> dict:
    """Clean stops % (the 0.15 s standard), his best run of clean stops in a row (a level up starts
    it over) and per level name, his top level, the median time to stop, his shots."""
    def inside(r: dict) -> bool:
        return wins is None or any(a - slack <= r.get("t", 0) <= b + slack for a, b in wins)
    stops = [r for r in rs if "result" in r and inside(r)]
    ends = [r for r in rs if r.get("event") in ("complete", "timeup")]
    end = ends[-1] if ends else {}
    clean = sum(standard(r) for r in stops)
    best = run = 0
    bests: dict[str, int] = {}
    was = None
    for r in stops:
        lv = level_of(r)
        run = run + 1 if r.get("clean") and lv == was else int(bool(r.get("clean")))
        was = lv
        best = max(best, run)
        bests[LEVELS[lv]] = max(bests.get(LEVELS[lv], 0), run)
    ups = [level_of(r) for r in rs if r.get("event") == "level" and inside(r)]
    enough = len(stops) >= MIN_STOPS or bool(end)
    return {
        "stops": len(stops), "clean": clean,
        "clean_pct": round(100 * clean / len(stops), 1) if stops and enough else None,
        "best_streak": best, "bests": bests,
        "level": max([level_of(r) for r in stops] + ups, default=0),
        "results": dict(Counter(r["result"] for r in stops)),
        "stop_ms": median([r["stop_ms"] for r in stops if isinstance(r.get("stop_ms"), (int, float))]),
        "trend_ms": trend_ms(stops),
        "shots": sum(r.get("event") == "shot" and inside(r) for r in rs),
        "complete": end.get("event") == "complete", "ended": end.get("event"), "ended_t": end.get("t"),
    }


def trend_ms(stops: list[dict]) -> list[int | None]:
    """The median ms to stop of each TREND_EVERY stops in turn (None: none of them stopped), as the
    plugin's end screen shows it (an even count: the middle two's mean, rounded down)."""
    out: list[int | None] = []
    for i in range(0, len(stops), TREND_EVERY):
        m = median([r["stop_ms"] for r in stops[i:i + TREND_EVERY] if isinstance(r.get("stop_ms"), int)])
        out.append(None if m is None else int(m))
    return out


def gate(g: dict) -> str | None:
    """Why the session can't count: fewer than SESSION_STOPS judged stops (a complete session has
    its session's stops: SESSION_STOPS, the self-test's TEST_STOPS). None: it counts."""
    if g["complete"] or g["stops"] >= SESSION_STOPS:
        return None
    return f"{g['stops']} of {SESSION_STOPS} stops judged"


# ---- the headless self-test (coach.serverdrills.SelfTest, tools/peekserver/e2e.py)

TEST_UP = 2  # the self-test's level up: 2 clean stops of 2


def test_stage(tmp: Path, n: int) -> dict:
    """TEST_STOPS stops, then complete, from normal with no bests, up a level on TEST_UP stops.
    The plugin runs the bot playing him on each cue and stops it dead, except every third stop
    where it just lets go (a slow stop); it "holds" attack through the rest after the second stop
    (one shot). So clean, clean: fast after stop 2; slow, clean, clean: chain after stop 5 (later
    when the bot sticks on a cue, cue_speed 0: a no_move)."""
    return {"stops": TEST_STOPS, "level": 0, "bests": [0] * len(LEVELS), "up": TEST_UP}


def _levels_ok(rs: list[dict]) -> list[tuple[str, bool]]:
    """Each level reached in turn, its streak started over, its best kept, chain with no rest."""
    lv = [level_of(r) for r in rs]
    firsts = [r for i, r in enumerate(rs) if i and lv[i] != lv[i - 1]]
    chain = [r.get("gap_ms") for r in rs if level_of(r) == 2]
    rested = [r["gap_ms"] for r in rs if level_of(r) < 2 and isinstance(r.get("gap_ms"), int)]
    kept = all(r.get("level_best") == max(q.get("streak", 0) for q in rs[:i + 1] if level_of(q) == level_of(r))
               for i, r in enumerate(rs))
    return [("80 % clean took him up to fast, then chain", lv == sorted(lv) and set(lv) == {0, 1, 2}),
            ("his streak started over at each level up", bool(firsts) and all(r.get("streak", 0) <= 1 for r in firsts)),
            ("his best streak was kept per level", bool(rs) and kept),
            ("chain cues came straight after the stop, no rest",
             bool(chain) and all(isinstance(g, int) and g <= 100 for g in chain)),
            ("normal and fast cues kept their rest", bool(rested) and all(g >= 600 for g in rested))]


def test_checks(reps: list[dict]) -> list[tuple[str, bool]]:
    rs = [r for r in reps if "result" in r]
    return [("every stop was judged", bool(rs) and all(r["result"] in ("clean", "slow", "overshoot", "late", "no_move")
                                                        for r in rs)),
            ("a dead stop was clean", any(r["result"] == "clean" for r in rs)),
            ("letting go was not clean", any(r["result"] in ("slow", "late") for r in rs)),
            ("clean stops in a row made a streak", any(r.get("streak", 0) >= 2 for r in rs)),
            ("nothing to shoot at any stop: rifle empty, no knife", bool(rs) and all(r.get("dry") is True for r in rs)),
            ("an attack press was counted as a shot", any(r.get("shots", 0) >= 1 for r in rs)),
            ("every cue played its sound (run and STOP)", bool(rs) and all(r.get("sounds") == 2 for r in rs)),
            *_levels_ok(rs)]
