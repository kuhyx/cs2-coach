"""Trade drill hints: where the killer will be on a spot he keeps missing (plugins/TradeDrill/TradeDrill.Hint.cs).

Review 1797606066: at "TRADE!" he looked at the Long A doors with no enemy in view, 16 timeouts had 0 hits.
After a missed_unseen or missed_noshot, or HINT_ROW non-trades in a row on a spot, its next HINT_REPS reps
are hinted: through their wait a red head-height line where the killer will stand and a HUD line "killer:
Long Doors, 1580 u, front-left". A rep where he saw the killer in under HINT_SAW_S (saw_s) ends the spot's
hints. Each rep row logs "hint" (Model.cs Progress.Record, replayed here).
"""
from __future__ import annotations

HINT_REPS = 2          # hinted reps a trigger brings
HINT_ROW = 2           # non-trades in a row that bring them
HINT_SAW_S = 1.0       # seen this fast: no hints after the rep
TRIGGERS = ("missed_unseen", "missed_noshot", "no_swing", "blind_fire")  # a long swing's too (coach.tradesight)
CHECK = "a spot missed unseen/no shot or twice in a row showed the killer's mark on its next 2 reps"


def hinted(reps: list[dict]) -> list[bool]:
    """Each rep row hinted or not by the rule, a session's reps in order."""
    left: dict[object, int] = {}
    row: dict[object, int] = {}
    out = []
    for r in reps:
        s = r.get("spot")
        out.append(left.get(s, 0) > 0)
        left[s] = max(0, left.get(s, 0) - 1)
        row[s] = 0 if r.get("traded") else row.get(s, 0) + 1
        saw = r.get("saw_s")
        if isinstance(saw, (int, float)) and saw < HINT_SAW_S:
            left[s] = 0
        elif r.get("result") in TRIGGERS or row[s] >= HINT_ROW:
            left[s] = HINT_REPS
    return out


def hint_ok(reps: list[dict]) -> bool:
    """Every row's "hint" as the rule says, and one hinted rep seen (the self-test's staged miss brings one)."""
    want = hinted(reps)
    return any(want) and [r.get("hint") for r in reps] == want
