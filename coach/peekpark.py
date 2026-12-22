"""The peek drill's cap on a spot's reps in the later laps (plugins/PeekReplay/Park.cs), [1797601701-0].

Review 1797601701: in lap 2 B vs Catwalk ran alone for 79 reps in a row (rows 195 to 273, about 626 s); it needed 3
head-first wins in a row, which he never got, and his stop fell apart on the way (8 moving first shots in rows 217
to 230). After lap 1 a spot not cleared at its LATER_CAP-th rep of the later laps, or with MOVING_CAP first shots on
the move (a late release too, FirstStop.Moving) in its last MOVING_REPS reps there, is parked for the rest of the
block (the session, coach.blocks): the lap goes on with the other spots, and with none left the next lap brings
the cleared ones back as rechecks. Every spot parked: all come back, their counts anew. Its row logs
"parked_reason" ("reps" or "moving") and "hud_park"; the flash "PARKED 15" (the reps; a park by Slump.cs: "PARKED 6",
the losses in a row) replaces that rep's result, no new HUD line, and the spot and reason go to his console
[1797866339-1]. checks() is the e2e's: the self-test parks at TEST_CAP reps, and a
later lap's spot can't clear in fewer (PeekReplay.Test.cs tells a miss after its first win there).
"""
from __future__ import annotations

import re
from collections import Counter

from coach.peekpool import AWAY
from coach.peeklate import moving
from coach.peektest import TEST_LAP_WINS

LATER_CAP = 15      # Park.cs Progress.LaterCap: a spot's reps in the later laps of a block
MOVING_CAP, MOVING_REPS = 4, 10  # moving first shots in its last later-lap reps that park it
TEST_CAP = 3        # the self-test's cap (PeekReplay.Stage.cs NewProgress)
CHECK = (f"later laps capped: a spot not cleared at its {TEST_CAP}th later-lap rep was parked (parked_reason reps), "
         "never played again while parked, every row's parked_reason by the rule, each park said as PARKED and a number")
SAID = re.compile(r"PARKED \d+")  # a parking rep's HUD sentence (PeekReplay.Park.cs)


def replay(reps: list[dict], need: int = TEST_LAP_WINS, cap: int = LATER_CAP) -> tuple[list[str | None], bool]:
    """Park.cs replayed on the rep rows: each rep's parked_reason by the rule, and whether no parked spot was played."""
    spots = {r.get("spot") for r in reps}
    later: Counter = Counter()
    run: Counter = Counter()
    moves: dict = {}
    parked: set = set()
    lap, ok, out = 1, True, []
    for r in reps:
        s, k = r.get("spot"), r.get("lap", 1)
        if k != lap and parked >= spots:  # NewLap: every spot parked, all back
            parked, later, moves = set(), Counter(), {}
        lap = k
        why = None
        if r.get("result") not in AWAY:
            ok &= s not in parked
            run[(k, s)] = run[(k, s)] + 1 if r.get("counted") else 0
            if k > 1:
                later[s] += 1
                moves[s] = (moves.get(s, "") + ("M" if moving(r) else "-"))[-MOVING_REPS:]
                if run[(k, s)] < need:
                    why = "reps" if later[s] >= cap else "moving" if moves[s].count("M") >= MOVING_CAP else None
        if why:
            parked.add(s)
        out.append(why)
    return out, ok


def said(r: dict) -> bool:
    """A rep row's "hud_park": one word and one number if the rep parked its spot, else nothing."""
    say = r.get("hud_park")
    if r.get("parked_reason") or r.get("slump_parked"):
        return isinstance(say, str) and SAID.fullmatch(say) is not None
    return say is None


def checks(reps: list[dict], need: int = TEST_LAP_WINS, cap: int = TEST_CAP) -> list[tuple[str, bool]]:
    """The self-test's: a spot was parked on its reps, and every row's parked_reason is the rule's, its sentence short."""
    want, ok = replay(reps, need, cap)
    return [(CHECK, "reps" in want and ok and want == [r.get("parked_reason") for r in reps]
             and all(said(r) for r in reps))]
