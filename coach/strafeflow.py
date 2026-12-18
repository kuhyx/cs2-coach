"""Counter-strafe flow: A-D and stop dead on the cue, no shooting, no bots (plugins/StrafeFlow).

kuhy, 2026-12-17: "make a VERY MINIMALISTIC just moving A/D drill ... JUST MOVEMENT NO SHOOTING,
or 'flow of counter strafe' to see how long I can keep it up". The plugin cues A or D, then STOP;
a stop is clean when he is under the gun's accurate speed (strafedrill.limit) within 0.15 s and
stays under it. Plugin rows in csgo/strafeflow/results.jsonl:

    {"t", "session", "map", "stop", "dir": "A|D", "result": "clean|slow|overshoot|late|no_move",
     "clean", "stop_ms": int|null, "cue_speed", "peak", "limit", "streak", "best",
     "shots": his attack presses so far, "dry": he had nothing to shoot (rifle empty, no knife)}
    {"t", "session", "map", "event": "shot", "shot", "phase": "rest|move|stop", "weapon", "ammo"}
                 an attack press (review 1797520644: he fired in a no-shooting drill; now his
                 rifle is empty, his knife gone, and the HUD flashes "NO SHOOTING: A/D only")
    {"t", "session", "map", "event": "complete|timeup", "stops", "clean", "best"}
    {"t", "session", "map", "event": "ready"}   first, once it loads with the session (coach.pluginready)

score() gives clean_pct (the drill metric), best_streak (his flow) and shots (presses).
"""
from __future__ import annotations

from collections import Counter
from pathlib import Path

from coach.analyze import MAX_SPEED
from coach.strafedrill import limit
from coach.xhairscore import median

TEST_MAP = "de_dust2"
WEAPON = "weapon_ak47"
TEST_STOPS = 12
MIN_STOPS = 20       # stops before clean_pct counts (unless the session ended)
CLIENT_CFG = None    # nothing to bind: A and D are his own keys


def maps(candidates: list[str]) -> list[str]:
    """Any map: he only needs room to strafe where he spawns."""
    return list(candidates)


def session(mp: str, stops: int = 0, weapon: str = WEAPON) -> dict:
    """The drill part of session.json. `stops`: complete after this many (0: when time is up)."""
    return {"weapon": weapon, "limit": limit(weapon),
            "top": MAX_SPEED.get(weapon.removeprefix("weapon_"), 230), "stops": stops}


def score(rs: list[dict], wins: list[tuple[float, float]] | None = None, slack: float = 5.0) -> dict:
    """Clean stops %, his best run of clean stops in a row, the median time to stop, his shots."""
    def inside(r: dict) -> bool:
        return wins is None or any(a - slack <= r.get("t", 0) <= b + slack for a, b in wins)
    stops = [r for r in rs if "result" in r and inside(r)]
    ends = [r for r in rs if r.get("event") in ("complete", "timeup")]
    end = ends[-1] if ends else {}
    clean = sum(bool(r.get("clean")) for r in stops)
    best = run = 0
    for r in stops:
        run = run + 1 if r.get("clean") else 0
        best = max(best, run)
    enough = len(stops) >= MIN_STOPS or bool(end)
    return {
        "stops": len(stops), "clean": clean,
        "clean_pct": round(100 * clean / len(stops), 1) if stops and enough else None,
        "best_streak": best,
        "results": dict(Counter(r["result"] for r in stops)),
        "stop_ms": median([r["stop_ms"] for r in stops if isinstance(r.get("stop_ms"), (int, float))]),
        "shots": sum(r.get("event") == "shot" and inside(r) for r in rs),
        "complete": end.get("event") == "complete", "ended": end.get("event"), "ended_t": end.get("t"),
    }


# ---- the headless self-test (coach.serverdrills.SelfTest, tools/peekserver/e2e.py)

def test_stage(tmp: Path, n: int) -> dict:
    """TEST_STOPS stops, then complete. The plugin runs the bot playing him on each cue and
    stops it dead, except every third stop where it just lets go (a slow stop); it "holds"
    attack through the rest after the second stop (one shot)."""
    return {"stops": TEST_STOPS}


def test_checks(reps: list[dict]) -> list[tuple[str, bool]]:
    rs = [r for r in reps if "result" in r]
    return [("every stop was judged", bool(rs) and all(r["result"] in ("clean", "slow", "overshoot", "late", "no_move")
                                                        for r in rs)),
            ("a dead stop was clean", any(r["result"] == "clean" for r in rs)),
            ("letting go was not clean", any(r["result"] in ("slow", "late") for r in rs)),
            ("clean stops in a row made a streak", any(r.get("streak", 0) >= 2 for r in rs)),
            ("nothing to shoot at any stop: rifle empty, no knife", bool(rs) and all(r.get("dry") is True for r in rs)),
            ("an attack press was counted as a shot", any(r.get("shots", 0) >= 1 for r in rs))]
