"""The strafe drill judges the whole burst, not just the first shot (plugins/StrafeDrill/StrafeDrill.Burst.cs).

Plan reports/review-plan-2026-12-19.md, P2: Mirage r7 and 411 r16 showed a still first shot, then a moving
burst. The plugin reads his speed at every shot of a rep; any shot over the gun's limit ends the rep "moving"
at once, a still or counter first shot included, so it counts in moving_pct like a moving first shot and never
as a counter or a release (score(): "moving" is true on its row). Each rep row has "shot_speeds" (his speed at
each shot), "moving_shot_n" (the shot that ended the rep moving, 1 = the first; null: none) and "burst_moving"
(the shots after the first over the limit, the peeks drill's name; null: no shot). The HUD result line stays
one word + one number (MOVING +12 u/s). The self-test pushes the bot playing me sideways in the fight after a
first shot that did not move ("test_burst"), until a rep ends moving on a later shot.
"""
from __future__ import annotations

LOGGED = "every shot's speed was logged, and which shot moved: shot_speeds, moving_shot_n, burst_moving"
LATER = "a still first shot, then a moving one: the rep ended moving on that later shot, counted moving"


def _num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _row(r: dict) -> bool:
    v, lim, n = r.get("shot_speeds"), r.get("limit") or 0, r.get("moving_shot_n")
    if not isinstance(v, list) or not all(_num(x) for x in v):
        return False
    if not v:
        return n is None and r.get("burst_moving") is None
    return r.get("burst_moving") == sum(x > lim for x in v[1:]) and n == (len(v) if r.get("result") == "moving" else None)


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    shot = [r for r in reps if "shot_speeds" in r or _num(r.get("speed"))]
    return [(LOGGED, bool(shot) and all(_row(r) for r in shot)),
            (LATER, any((r.get("moving_shot_n") or 0) >= 2 and r.get("moving") is True and r.get("stop") != "moving"
                        and r["shot_speeds"][-1] > (r.get("limit") or 0) for r in shot if _row(r)))]
