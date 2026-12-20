"""The peek drill clears a spot on its recent record (plugins/PeekReplay/Recent.cs), [1797601184-0].

Review 1797601184: spot 11 cleared after 2 counted wins in 10 reps (8 losses), spot 5 after 2 in 11 and
spot 3 after 2 in 10, so the 12/12 cleared hid three spots he hadn't solved. Lap 1 now clears a spot only
once WINS_NEEDED of its last RECENT reps are counted wins (head first or one shot, not moving, no hint, not
swapped); older wins don't count. The later laps keep LAP_WINS in a row. The HUD shows the record next to
the spot ("last 3: W L W", oldest first, "-" a rep not taken yet; it replaces the wins/tries total).
The end row ("complete" or "timeup") logs "cleared_after": {label: the reps lap 1 took to clear the spot,
or null}, so the coach can rank the hardest spots across sessions. A rep he was away for (AWAY) is none.
coach.peekpool's clean session (every rep of a spot counted) is a spot cleared after WINS_NEEDED reps.

checks() is the e2e's PeekReplay self-test: coach.peektest's checks on the reps, and these on the rows.
"""
from __future__ import annotations

from coach import peekangle, peekback, peekbias, peekearly, peekfirstoff, peeknadefight, peeknadeuse, peekoff, peekother, peekpark, peekprep, peeksight, peekslow, peekslump, peekstage, peekstopcheck, peekstuck, peektest, peekutilfirst
from coach.peekreplay import AWAY

RECENT = 3       # Recent.cs Progress.Recent: the reps a spot's clear looks at
TEST_NEED = 1    # coach.peektest.stage's wins_needed
ENDS = ("complete", "timeup")
RULE = (f"lap 1 by the recent record: no spot played on once enough of its last {RECENT} reps were counted wins")
LOGGED = "the end row's cleared_after: each spot's reps to its lap 1 clear (null: not cleared)"


def _taken(reps: list[dict]) -> list[dict]:
    return [r for r in reps if r.get("lap", 1) == 1 and r.get("result") not in AWAY]


def cleared_after(reps: list[dict], need: int) -> tuple[dict[str, int | None], bool]:
    """label -> the reps lap 1 took to clear it (None: not cleared), and whether no spot was played on after."""
    window = max(RECENT, need)
    n: dict[str, int] = {}
    last: dict[str, list[bool]] = {}
    out: dict[str, int | None] = {}
    by_rule = True
    for r in _taken(reps):
        label = r.get("label")
        if out.get(label) is not None:
            by_rule = False  # played on after its clear
            continue
        n[label] = n.get(label, 0) + 1
        last[label] = (last.get(label, []) + [r.get("counted") is True])[-window:]
        out[label] = n[label] if sum(last[label]) >= need else None
    return out, by_rule


def checks(rows: list[dict], more_maps: bool = False, need: int = TEST_NEED) -> list[tuple[str, bool]]:
    """The self-test's checks on every row (serverdrills SelfTest rows=True): peektest's on the reps, then these."""
    reps = [r for r in rows if "result" in r]
    end = next((r for r in reversed(rows) if r.get("event") in ENDS), {})
    want, by_rule = cleared_after(reps, need)
    logged = end.get("cleared_after")
    return [
        *peektest.checks(reps, more_maps=more_maps),
        *peeknadeuse.checks(reps)[:2 if more_maps else 3],
        *peekprep.checks(reps)[:2 if more_maps else 3],  # Prep on nade spots (PeekReplay.Prep.cs), staged in a later lap too  # util first (PeekReplay.Nades.cs): its staged rep needs a later lap
        *peekother.checks(reps)[:2 if more_maps else 3],
        *peeknadefight.checks(reps)[:2 if more_maps else 3],  # no grenade in the fight (NadeFight.cs)
        *peekangle.checks(reps)[:2 if more_maps else 3],  # util at his angle, not a dry peek (Angle.cs)
        *peekutilfirst.checks(reps)[:2 if more_maps else 3],  # util first (UtilFirst.cs)
        *peekstage.checks(reps),  # the stage ladder (Stage.cs)
        *([] if more_maps else peekpark.checks(reps)),  # the later laps' cap (Park.cs)
        *peekstopcheck.checks(reps),  # a stop-check rep after moving shots (StopCheck.cs)
        *peekslump.checks(reps),  # a spot lost in a row is parked till the next lap (Slump.cs)
        *peekslow.checks(reps)[:2 if more_maps else 3],  # no shot on an AWP spot, a late sighting (Slow.cs)
        *peekback.checks(reps),  # a spot back from rest comes first (Back.cs)
        *peekstuck.checks(reps)[:3 if more_maps else 4],  # a bot that never came is no timeout_afk (Stuck.cs)
        *peekoff.checks(reps)[:3 if more_maps else 4],  # an off-script duel counts neither way (Off.cs)
        *peeksight.checks(rows),  # his crosshair at first sight (PeekReplay.Offset.cs)
        *peekbias.checks(reps),  # its height bias per spot (PeekReplay.Bias.cs)
        *peekearly.checks(reps),  # a shot before the head showed (PeekReplay.Early.cs)
        *peekfirstoff.checks(reps),  # where his first bullet passed the head (PeekReplay.FirstOff.cs)
        (RULE, bool(want) and by_rule),
        (LOGGED, isinstance(logged, dict) and want.keys() <= logged.keys()
         and all(logged[k] == want.get(k) for k in logged)),
    ]
