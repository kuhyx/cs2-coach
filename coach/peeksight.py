"""Where the bot came against his crosshair at his first sight of him (plugins/PeekReplay/PeekReplay.Offset.cs), [1797601701-1].

Review 1797601701: 10 B vs Catwalk losses had no shot, 5 in a row (rows 198 to 202): the bot came from the
second angle and he never fired. At his first sight of the bot (sight_gt) every rep row logs "sight_dyaw", the
view-angle degrees from his crosshair to the bot's head left (+) or right (-), and "sight_dpitch", his crosshair
above (+, too high) or under (-) it (null both: no sight). A "lost" rep with no shot says it in the headline in
place of "LOST": "LOST: he came 31° LEFT of your crosshair" ("on your crosshair" within ON_CROSS_DEG). The end of
the block (the end row, "timeup" or "complete") logs "sight_avg": {label: [mean dpitch, mean dyaw, reps]} over
the session's reps with a sight, not an away one, and the Done screen lists them ("B vs Catwalk: 1.8° HIGH,
12° RIGHT (7 reps)", the crosshair against the head). score() gives the same per spot for the drill's windows.
Idea 1797684198-3 (the per-rep running mean of sight_dpitch on the HUD) is coach.peekbias.

checks() is the e2e's: both fields logged on every rep, numbers exactly when it had a sight; the end row's
sight_avg is the rows' means.
"""
from __future__ import annotations

from coach.peekpool import AWAY

ON_CROSS_DEG = 2.0   # PeekReplay.Offset.cs OnCrossDeg: within this he came on the crosshair
TOL = 0.11           # the plugin means rounded values in C#, then rounds again
ENDS = ("complete", "timeup")
LOGGED = ("every rep logs sight_dpitch and sight_dyaw, his crosshair against the bot's head at first sight "
          "(numbers in range exactly when it had a sight_gt)")
AVG = "the end row's sight_avg is each spot's mean sight_dpitch and sight_dyaw over its reps with a sight"


def _num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def sighted(r: dict) -> bool:
    """A rep with both offsets, not one he was away for."""
    return r.get("result") not in AWAY and _num(r.get("sight_dpitch")) and _num(r.get("sight_dyaw"))


def avg(reps: list[dict]) -> dict[str, list[float]]:
    """label -> [mean dpitch, mean dyaw, reps], over its sighted reps."""
    by: dict[str, list[dict]] = {}
    for r in filter(sighted, reps):
        by.setdefault(r.get("label") or "", []).append(r)
    return {k: [round(sum(r["sight_dpitch"] for r in v) / len(v), 1), round(sum(r["sight_dyaw"] for r in v) / len(v), 1),
                len(v)] for k, v in by.items()}


def told(dyaw: float) -> str:
    """The headline of a lost rep with no shot (CameTold)."""
    if abs(dyaw) < ON_CROSS_DEG:
        return "LOST: he came on your crosshair, no shot"
    return f"LOST: he came {abs(dyaw):.0f}° {'LEFT' if dyaw > 0 else 'RIGHT'} of your crosshair"


def score(rs: list[dict], wins: list[tuple[float, float]] | None = None, slack: float = 5.0) -> dict:
    """sight_avg over the rep rows inside the drill windows (all, if none)."""
    reps = [r for r in rs if "result" in r and (wins is None or any(a - slack <= r.get("t", 0) <= b + slack for a, b in wins))]
    return {"sight_avg": avg(reps)}


def _logged(r: dict) -> bool:
    p, y = r.get("sight_dpitch"), r.get("sight_dyaw")
    if "sight_dpitch" not in r or "sight_dyaw" not in r:
        return False
    if r.get("sight_gt") is None:
        return p is None and y is None
    return _num(p) and _num(y) and abs(p) <= 90 and abs(y) <= 180


def _same(got: object, want: list[float]) -> bool:
    return (isinstance(got, list) and len(got) == 3 and all(map(_num, got)) and got[2] == want[2]
            and abs(got[0] - want[0]) <= TOL and abs(got[1] - want[1]) <= TOL)


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    reps = [r for r in rows if "result" in r]
    end = next((r for r in reversed(rows) if r.get("event") in ENDS), {})
    mine = [r for r in reps if r.get("session") == end.get("session") and r.get("map") == end.get("map")]
    want, got = avg(mine), end.get("sight_avg")
    return [(LOGGED, any(map(sighted, reps)) and all(map(_logged, reps))),
            (AVG, bool(want) and isinstance(got, dict) and got.keys() == want.keys()
             and all(_same(got[k], want[k]) for k in want))]
