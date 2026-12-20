"""The peek drill's difficulty ladder for spots he can't win (plugins/PeekReplay/Stage.cs), [1797684198-0].

Review 1797684198: Mid Doors vs CTSpawn went 0 for 9, Mid Doors vs Long A had 1 counted win in 9: the same misses
(pistol spam, sprays at 2300 u) at 1 HP against a full-armour bot taught him nothing there. Every spot starts on
TOP, today's drill. A rep is a ladder 'W' ("stage_win": won, head first or one shot, not moving, no hint) or not:
DROP_REPS reps at a stage with no 'W' take a spot one down, RAISE_WINS 'W' in its last RAISE_REPS take a lower one
up; a step starts its record again. Stage 0: the killer has no helmet (a USP or P250 head tap kills) and reacts
LOW_REACT_X slower. He stays at 1 HP, no armor, on every stage (kuhy, 2026-12-17: "ALWAYS make me have LOWEST
POSSIBLE HP"), so the review's stage 1 (helmet on, he at 100 HP) is left out, as in the trade drill's ladder
(coach.tradestage). Only TOP wins clear a spot ("counted") and count in head_first_pct (coach.peekreplay.score
takes it over the TOP reps; "low_reps" and "low_head_first" apart). A row without "stage" (an older plugin): TOP.

checks() is the e2e's: the self-test starts its last spot at stage 0 and ends only once a spot went up.
"""
from __future__ import annotations

from coach.peekpool import AWAY

TOP = 1                # Stage.cs Progress.Top: today's drill
DROP_REPS = 6          # reps at a stage with no 'W' that take it one down
RAISE_WINS, RAISE_REPS = 2, 3  # 'W' in its last reps that take a lower stage one up
LOW_REACT_X = 1.5      # stage 0: the killer's reaction this many times slower
STAGED = (f"stage ladder: a spot below the top fought a killer with no helmet and went up after {RAISE_WINS} "
          f"head-first wins in {RAISE_REPS}")
RULE = "stage ladder by the rule: every rep's stage and step replayed from its spot's wins, no win below the top counted"


def stage(r: dict) -> int:
    """A rep row's stage."""
    s = r.get("stage")
    return s if isinstance(s, int) else TOP


def top(r: dict) -> bool:
    """A rep at the top stage (today's drill)."""
    return stage(r) >= TOP


def low(reps: list[dict]) -> dict:
    """score()'s reps below the top: how many, and their head-first wins."""
    lo = [r for r in reps if not top(r)]
    return {"low_reps": len(lo), "low_head_first": sum(bool(r.get("won") and r.get("head_first")) for r in lo)}


def ladder_ok(reps: list[dict]) -> bool:
    """Every rep row's "stage" and "stage_moved" as the rule says, from its spot's first stage and "stage_win"."""
    at: dict[object, int] = {}
    steps: dict[object, str] = {}
    ok = False
    for r in reps:
        if r.get("result") in AWAY:
            continue
        k = r.get("spot")
        s = at.setdefault(k, r.get("stage") if r.get("stage") in (0, TOP) else TOP)
        rec = (steps.get(k, "") + ("W" if r.get("stage_win") else "L"))[-DROP_REPS:]
        moved = (1 if s < TOP and rec[-RAISE_REPS:].count("W") >= RAISE_WINS
                 else -1 if s > 0 and len(rec) >= DROP_REPS and "W" not in rec else 0)
        if r.get("stage") != s or r.get("stage_moved") != moved or (s < TOP and r.get("counted")):
            return False
        at[k], steps[k] = s + moved, rec if moved == 0 else ""
        ok = True
    return ok


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's: a low spot staged and raised, and the ladder by the rule."""
    return [
        (STAGED, any(r.get("stage") == 0 and r.get("killer_helmet") is False for r in reps)
         and any(r.get("stage_moved") == 1 for r in reps)),
        (RULE, ladder_ok(reps)),
    ]
