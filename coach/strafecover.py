"""Strafe drill: the walk-in bot out from behind cover, hits through a wall (review 1798650060, StrafeDrill.Cover.cs).

At Bombsite B vs Catwalk he walked in to a place where 9 of 40 sight traces were clear, and the first head hits did 28,
47 and 50 damage, not 109. The plugin's rep rows carry "cover" (his arrival, traced from both ends of the strafe: None
clear, "path"/"side" moved, "none" no clear place in reach) and "cover_u" (how far), and "through_wall" (the weakest
head hit under WALL_SHARE of the gun's usual damage; None: no head hit) with "head_dmg" and "head_usual". Such a rep adds
no weight. score() counts them; older rows have none of these fields and count as nothing.
"""
from __future__ import annotations

from coach import guntap

WALL_SHARE = 0.6
SLACK = 0.15    # the plugin's usual damage (his real distance) against guntap's (the spot's distance)
BAD = 2.0       # what a failed rep adds to its spot's weight (plugins/StrafeDrill/Model.cs)
MOVED = ("path", "side")
LOGGED = "each rep told if the walk-in bot was moved out from behind cover, and how far"
WALL = "the staged weak head hit was through a wall: never clean, no weight, the gun's usual damage right"


def score(reps: list[dict]) -> dict:
    """"through_wall": reps with a head hit through a wall; "covered": the spots with no clear place for the bot."""
    return {"through_wall": sum(r.get("through_wall") is True for r in reps),
            "covered": sorted({str(r.get("label")) for r in reps if r.get("cover") == "none"})}


def _logged(r: dict) -> bool:
    return "cover" in r and r["cover"] in (None, "none", *MOVED) and (r.get("cover_u") is not None) == (r["cover"] in MOVED)


def _marked(r: dict) -> bool:
    """"through_wall" as its two damages say, and never on a clean win."""
    dmg, usual = r.get("head_dmg"), r.get("head_usual")
    if dmg is None or usual is None:
        return r.get("through_wall") is None
    return r.get("through_wall") is (dmg < WALL_SHARE * usual) and not (r["through_wall"] and r.get("clean"))


def _usual(r: dict) -> bool:
    want = guntap.hit_damage(r["weapon"], r.get("dist") or 0, guntap.HEAD)[0]
    return abs((r.get("head_usual") or 0) - want) <= SLACK * want


def _no_weight(reps: list[dict], i: int) -> bool:
    """The spot of the marked rep `i` did not get a failed rep's weight by its next rep."""
    now = reps[i]
    after = next((r for r in reps[i + 1:] if r.get("spot") == now.get("spot")), now)
    return (after.get("weight") or 0) - (now.get("weight") or 0) < BAD


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's."""
    staged = [r for r in reps if r.get("test_wall")]
    return [(LOGGED, bool(reps) and all(map(_logged, reps))),
            (WALL, bool(staged) and all(r.get("through_wall") and _usual(r) for r in staged) and all(map(_marked, reps))
             and all(_no_weight(reps, i) for i, r in enumerate(reps) if r.get("through_wall")))]
