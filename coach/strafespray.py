"""Strafe drill: a long-range held spray ends the rep "sprayed" (plugins/StrafeDrill/StrafeDrill.Spray.cs).

Review 1797862536: spot 23 (Long A vs Extended A, 916 u) took a full 20-round M4A1-S magazine for 0 damage and
ran 11.8 s with no new strafe in it. The xhair and peeks drills already end such reps (ideas 1797606364-4,
1797771641-4, 1797596495-0); the strafe drill had no such rule. At a spot LONG_DIST (850 u) or more with any gun
but the AWP or the Scout, the 5th shot of a run, each shot less than 0.25 s after the one before and no new
counter tap between them, ends the rep "sprayed" while the bot is still alive (a 5th shot that kills is a kill):
bad, +2 weight like a loss, never won. A shot on the move still ends the rep "moving" first. Its HUD sentence is
"SPRAYED 5" (one word and one number: the one sentence rule). Every rep row has "spray_run" (the longest such run)
and "spray_rule" (the rule held at its spot and gun). The self-test gives the bot of a staged long rep 5000 HP, so
the bot playing him sprays into it ("test_spray" on its row); its other reps keep their wins.
"""
from __future__ import annotations

SPRAYED = "sprayed"
SHOTS = 5
LONG_DIST = 850
BOLT = ("weapon_awp", "weapon_ssg08")
LOGGED = "every rep logged its longest held run (spray_run) and whether the long-spray rule held (spray_rule)"
STAGED = "a staged long rep ended sprayed at its 5th held shot, SPRAYED 5 on the HUD; every sprayed rep was long, no AWP or Scout"


def _n(v: object) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _logged(r: dict) -> bool:
    return _n(r.get("spray_run")) and r["spray_run"] >= 0 and isinstance(r.get("spray_rule"), bool)


def sprayed(r: dict) -> bool:
    """A sprayed rep as the plugin logs it: a long spot, no bolt gun, a held run of SHOTS, no win, its HUD sentence."""
    return (r.get("result") == SPRAYED and r.get("spray_rule") is True and _logged(r) and r["spray_run"] >= SHOTS
            and not r.get("won") and r.get("hud_result") == f"SPRAYED {SHOTS}" and (r.get("dist") or 0) >= LONG_DIST
            and r.get("weapon") not in BOLT)


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    rows = [r for r in reps if "result" in r and "spray_run" in r]
    return [(LOGGED, bool(rows) and all(map(_logged, rows))),
            (STAGED, any(r.get("test_spray") and sprayed(r) for r in rows)
             and all(sprayed(r) for r in rows if r.get("result") == SPRAYED))]


def score(reps: list[dict]) -> dict:
    """"sprayed": the reps a long held spray ended."""
    return {"sprayed": sum(r.get("result") == SPRAYED for r in reps)}
