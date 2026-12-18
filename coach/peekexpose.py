"""Against an AWP or a Scout, a peek win counts only with a short exposure (plugins/PeekReplay/PeekReplay.Expose.cs).

Review 1797601184: on spot 5 (M4 vs AWP) his 5 wins took 4.1 to 5.7 s and 7 to 11 shots, 3 of them body first,
and his 4 losses came 2.4 to 3.1 s in: he won by soaking the AWP's misses, which a real AWPer won't give him.
On a spot whose killer had an AWP or a Scout (SNIPERS) every rep row logs "exposed_s": the seconds the killer
saw him (Game.Spotted, summed over every time he was in view, up to the rep's end; cover pauses it). A win
(not won_moving) with exposed_s over EXPOSED_MAX_S is WON_EXPOSED and not counted, so it clears and rests no
spot (coach.peekpool), told "WON, in his scope 2.3 s: not counted. Jiggle, then burst". Other spots: null.
The self-test's session has no AWP spot: once a rep ended no_followup (coach.peekfollow) it times the next rep
staged for nothing else as one, against TEST_EXPOSED_MAX_S, until one ended won_exposed ("test_expose").
"""
from __future__ import annotations

WON_EXPOSED = "won_exposed"
WON_MOVING = "won_moving"  # coach.peekreplay.WON_MOVING: a moving win stays that
EXPOSED_MAX_S = 1.2        # PeekReplay.Expose.cs ExposedMaxS
TEST_EXPOSED_MAX_S = 0.0   # TestExposedMaxS: the staged rep's limit
SNIPERS = ("weapon_awp", "weapon_ssg08")
LOGGED = "every rep logs exposed_s, seconds in the killer's view, on an AWP or Scout spot (or the staged rep), else null"
RULE = f"a win was {WON_EXPOSED} exactly when exposed_s passed {EXPOSED_MAX_S} s (the staged rep: {TEST_EXPOSED_MAX_S} s), never counted"
STAGED = f"the staged rep, timed as an AWP spot, was won in view: {WON_EXPOSED}, not counted"


def timed(r: dict) -> bool:
    """The rep's exposure was timed: an AWP or Scout killer, or the self-test's staged rep."""
    return r.get("killer_weapon") in SNIPERS or r.get("test_expose") is True


def exposed(r: dict) -> bool:
    """Its time in the killer's view passed the limit."""
    s = r.get("exposed_s")
    return timed(r) and isinstance(s, (int, float)) and s > (TEST_EXPOSED_MAX_S if r.get("test_expose") else EXPOSED_MAX_S)


def _logged(r: dict) -> bool:
    s = r.get("exposed_s")
    return (isinstance(s, (int, float)) and s >= 0) if timed(r) else "exposed_s" in r and s is None


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    won = [r for r in reps if r.get("won") is True and r.get("result") != WON_MOVING]
    return [(LOGGED, bool(reps) and all(_logged(r) for r in reps)),
            (RULE, bool(won) and all((r.get("result") == WON_EXPOSED) is exposed(r) for r in won)
             and all(r.get("counted") is False for r in reps if r.get("result") == WON_EXPOSED)),
            (STAGED, any(r.get("test_expose") is True and r.get("result") == WON_EXPOSED and r.get("counted") is False
                         for r in reps))]
