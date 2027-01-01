"""Trade drill: he holds his spot until TRADE! (plugins/TradeDrill/TradeDrill.Leash.cs).

Review 1797609737: StartRep put him on his spot, but nothing held him there through the wait; 0.3 s after the
cue 5 of the 6 spot-2 frames had keys held (S, D+W, A, D+W, S), his position and view different every time, so
those reps did not replay "you stand where you stood". From the rep's clock to the cue, his 2D distance from his
spot over LEASH_U puts him back on it (position and view), the cue comes PUSH_S later, and the flash says "Hold
your spot until TRADE!". Each rep row logs "drift_u" (his largest distance in that wait) and "leash_resets";
from the cue on he moves freely. In the self-test the bot playing him is moved TEST_DRIFT_U off its spot in the
first rep's wait, so that rep alone is put back, once. cue_s counts the pushes: drawn_cue_s() takes them off.
Rows from before have neither field.
"""
from __future__ import annotations

from coach import tradegun

LEASH_U = 40.0          # his 2D distance from his spot in the wait: over this, back on it
PUSH_S = 0.5            # a reset puts the cue this much later
TEST_DRIFT_U = 100.0    # self-test: the bot playing him moved this far off its spot in the first rep's wait
LOGGED = f"every rep logged drift_u and leash_resets, a reset exactly when he drifted over {LEASH_U:g} u"
HELD = f"the first rep's staged drift ({TEST_DRIFT_U:g} u) put him back once; no other rep drifted"


def num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def resets(r: dict) -> int:
    """The rep's leash resets (0 in a row from before)."""
    n = r.get("leash_resets")
    return n if num(n) else 0  # type: ignore[return-value]


def drawn_cue_s(r: dict) -> float:
    """The rep's cue as drawn (1-2.5 s), its leash pushes and its wait for his gun (coach.tradegun) off cue_s."""
    return r.get("cue_s", 0) - PUSH_S * resets(r) - tradegun.held_s(r)


def leash_score(reps: list[dict]) -> dict:
    """The session's resets and the reps that had one, for the review; None before the leash."""
    if not any("leash_resets" in r for r in reps):
        return {"leash_resets": None, "leash_reps": None}
    return {"leash_resets": sum(resets(r) for r in reps), "leash_reps": sum(resets(r) > 0 for r in reps)}


def logged(r: dict) -> bool:
    n, u = r.get("leash_resets"), r.get("drift_u")
    return isinstance(n, int) and not isinstance(n, bool) and num(u) and (n > 0) is (u > LEASH_U)


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's leash checks over its rep rows."""
    first, rest = (reps[0], reps[1:]) if reps else ({}, [])
    return [(LOGGED, bool(reps) and all(logged(r) for r in reps)),
            (HELD, resets(first) == 1 and num(u := first.get("drift_u")) and u > LEASH_U
             and all(resets(r) == 0 for r in rest)), *tradegun.checks(reps)]
