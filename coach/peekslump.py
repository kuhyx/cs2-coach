"""The peek drill's park of a spot he keeps losing (plugins/PeekReplay/Slump.cs), [1797685314-1].

Review 1797685314: Upper Tunnel vs Upper Tunnel took 15 reps (about 2 of the 8.1 minutes on the map) with 0 wins, and
he got faster and sloppier with each try. A spot with SLUMP_REPS reps in a row in a lap without a win (a 'W' of the
stage ladder, "stage_win": coach.peekstage) is parked till the next lap: its block repeat stops, the rest of the lap
skips it and the next lap opens with it among the misses (the trade drill's lap cap, idea 1797609737-2). The rep that
parks it logs "slump_parked" and flashes "PARKED 6" (the losses in a row) in place of its result, no new HUD line. A rep the
block cap (coach.peekpark) parked on the same rep is that park's, not this one's. checks() is the e2e's: the
self-test has the park off (NO_SLUMP) and checks that no row parks and none is due.
"""
from __future__ import annotations

from collections import Counter

from coach.peekpool import AWAY

SLUMP_REPS = 6   # Slump.cs Progress.SlumpReps: reps in a row without a win, in a lap
NO_SLUMP = 1000  # Slump.cs Progress.NoSlump: the self-test's (PeekReplay.Stage.cs NewProgress), its staged cases lose more than 6 in a row
CHECK = ("the self-test's park of a lost spot is off: no row's slump_parked, and by the rule none is due "
         "(a parked spot is never played again in its lap)")


def replay(reps: list[dict], n: int = SLUMP_REPS) -> tuple[list[bool], bool]:
    """Slump.cs replayed on the rep rows: each rep's slump_parked by the rule, and whether no parked spot was replayed."""
    run: Counter = Counter()
    parked: set = set()
    ok, out = True, []
    for r in reps:
        key = (r.get("lap", 1), r.get("spot"))
        if r.get("result") in AWAY:
            out.append(False)
            continue
        ok &= key not in parked
        run[key] = 0 if r.get("stage_win") else run[key] + 1
        why = run[key] >= n and not r.get("parked_reason")
        if why:
            parked.add(key)
            run[key] = 0
        out.append(why)
    return out, ok


def checks(reps: list[dict], n: int = NO_SLUMP) -> list[tuple[str, bool]]:
    """The self-test's: every row's slump_parked is the rule's."""
    want, ok = replay(reps, n)
    return [(CHECK, bool(reps) and ok and want == [bool(r.get("slump_parked")) for r in reps])]
