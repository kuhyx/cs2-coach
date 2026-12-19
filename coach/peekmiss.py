"""After a missed AWP or Scout shot he gets off the angle (plugins/PeekReplay/PeekReplay.Miss.cs).

Round review 1797709033584 (round 5): his first AWP shot missed while he was still (29 u/s) and on him (0.3° off),
then he held the same angle and was killed 3.16 s later. The exposure clock (coach.peekexpose) sums his time in
the killer's view; it did not punish staying on the angle he had just missed from.
On a spot whose gun is an AWP or a Scout (SNIPERS), his shot with no hit after it starts a clock: still in the
killer's view MISS_S after it, before COVER_S in a row out of it, the rep ends STAYED, a loss, never counted,
flashed "MISSED: off the angle, re-peek elsewhere". COVER_S out of view he is off the angle and a re-peek is free.
Every rep row logs "miss_to_cover_s": from a miss to the start of his first COVER_S out of the killer's view
after it (null: no sniper spot, no miss, or he never got to cover). The self-test's session has no sniper
spot: once a rep ended moved_burst (coach.peekburst) it stages one rep as a sniper spot whose hits are not
told, until one ended STAYED ("test_miss").
"""
from __future__ import annotations

STAYED = "stayed_after_miss"
MISS_S = 0.5    # PeekReplay.Miss.cs MissS: in his view this long after a miss, the rep is lost
COVER_S = 1.0   # CoverS: out of his view this long, a re-peek is free
SNIPERS = ("weapon_awp", "weapon_ssg08")
LOGGED = "every rep logs miss_to_cover_s, a miss to his cover (null: no sniper spot, no miss or no cover), never negative"
RULE = f"a {STAYED} rep was on an AWP or Scout spot (or the staged rep), not won, not counted"
STAGED = f"the staged rep, a sniper spot whose hits were not told, ended {STAYED} (in his view {MISS_S} s after a miss)"

MANY = (RULE, STAGED)  # only a later lap has the staged rep (coach.peektest.MANY_REPS)


def sniper(r: dict) -> bool:
    """The rep's gun is a bolt-action sniper, or it is the self-test's staged miss rep."""
    return r.get("weapon") in SNIPERS or r.get("test_miss") is True


def _logged(r: dict) -> bool:
    s = r.get("miss_to_cover_s")
    return "miss_to_cover_s" in r and (s is None or isinstance(s, (int, float)) and not isinstance(s, bool) and s >= 0
                                       and sniper(r))


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    stayed = [r for r in reps if r.get("result") == STAYED]
    return [(LOGGED, bool(reps) and all(_logged(r) for r in reps)),
            (RULE, bool(stayed) and all(sniper(r) and r.get("won") is False and r.get("counted") is False for r in stayed)),
            (STAGED, any(r.get("test_miss") is True and r.get("my_hits") == 0 for r in stayed))]
