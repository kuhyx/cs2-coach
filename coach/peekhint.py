"""Where the fight was (plugins/PeekReplay/PeekReplay.Hint.cs, idea 1797596495-1): the marks rule replayed on the
bot e2e's rows (coach.peektest). After an unseen rep (coach.peekslow.unseen) or HINT_AFTER losses in a row on a
spot, its next HINT_REPS reps are hinted, and a hinted win never counts. A hinted rep's row says what the HUD
showed ("hint_said", idea 1798832836-7): the short SAYS, the long explanation being the console's.
"""
from __future__ import annotations

from coach import peekfollow, peekmiss, peekslow, peekstopcheck
from coach.peekreplay import AWAY

HINT_REPS, HINT_AFTER = 2, 2   # PeekReplay Model.cs Progress: hinted reps, after an unseen rep or this many LOSSES in a row
LOSSES = ("lost", "spray_miss", *peekfollow.LOSSES, "moved_burst", peekmiss.STAYED, "nade_unused", "no_util", "wrong_target", "peeked_with_nade", peekstopcheck.MOVING_AGAIN)
HINTED = (f"after an unseen rep (a timeout_unseen or timeout_slow, or a timeout_noshot the bot saw him late in) or {HINT_AFTER} losses ({', '.join(LOSSES)}) in a row on a spot, its next {HINT_REPS} reps were hinted, "
          "and only those; none counted")
SAYS = "Green: you, red: him"   # PeekReplay.Hint.cs HintSays
SHORT = f"a hinted rep's HUD said only {SAYS!r}"


def hints(reps: list[dict]) -> list[tuple[str, bool]]:
    """Where the fight was (PeekReplay.Hint.cs), the rule replayed on the rows (a spot's count goes on across
    laps; an away rep is none). The plugin hides the bot playing me's hits on its spray_miss spot's next
    reps too, until that spot's losses in a row brought its hints, so the e2e sees them."""
    left: dict = {}
    lost: dict = {}
    ok, seen = True, False
    for r in reps:
        if r.get("result") in AWAY:
            continue
        s = r.get("spot")
        want = left.get(s, 0) > 0
        ok &= bool(r.get("hint")) is want and not (want and r.get("counted"))
        seen |= want
        left[s] = left.get(s, 0) - want
        lost[s] = lost.get(s, 0) + 1 if r.get("result") in LOSSES else 0
        if peekslow.unseen(r) or lost[s] >= HINT_AFTER:
            left[s], lost[s] = HINT_REPS, 0
    said = [r["hint_said"] for r in reps if "hint_said" in r]
    return [(HINTED, seen and ok), (SHORT, bool(said) and all(t == SAYS for t in said))]
