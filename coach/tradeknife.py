"""Trade drill: no knife in the trade window (plugins/TradeDrill/TradeDrill.Knife.cs).

Review 1797606066: on spot 8 he pulled the knife after the cue in both laps (152.08 to 153.47 and 290.01 to
291.68), both reps timed out with 0 hits. Through a rep's wait and window the knife out for more than KNIFE_S
puts him back on his gun ("GUN OUT: no knife in a trade"); the rep row logs "knifed", and a knifed rep is no
trade: a kill in it ends "knifed", traded false. The self-test's rep TEST_REP (0-based) gives the bot playing
him the knife alone (a bot takes no `use`): that rep alone must be knifed, and not traded.
"""
from __future__ import annotations

KNIFE_S = 0.3          # the knife out this long: back on the gun, the rep knifed
TEST_REP = 2           # the self-test's knifed rep (its 3rd)
CHECK = "the rep with the knife out over 0.3 s was logged knifed, no trade; no other rep was"


def knifed(reps: list[dict]) -> int:
    """Reps he had the knife out in."""
    return sum(bool(r.get("knifed")) for r in reps)


def knife_ok(reps: list[dict]) -> bool:
    """Every rep row says "knifed"; the self-test's TEST_REP alone is knifed, and not traded."""
    return (len(reps) > TEST_REP and all(isinstance(r.get("knifed"), bool) for r in reps)
            and [i for i, r in enumerate(reps) if r["knifed"]] == [TEST_REP] and not reps[TEST_REP].get("traded"))
