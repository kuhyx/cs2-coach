"""A held CZ trigger is one tap, not two (plugins/PeekReplay/PeekReplay.Held.cs), [1797710335-4].

Review 1797710335: tap_gap was 100 ms on nearly every CZ rep (Underpass and Connector vs A). The auto gun's second
bullet, held not tapped, missed in 4 of 6 head-hit follow-ups, and 6- and 8-shot sprays at 350 u lost. With the CZ,
a shot within HELD_S of the head hit that left the bot alive (followup_s) is a held trigger, not the follow-up tap:
every rep row logs "held_auto". A rep he dies in after it ends HELD ("held_auto"), a loss (the hints and the
jitter's losses in a row, coach.peekjitter.LOSSES), flashed "CZ: tap, don't hold" in place of "LOST". A win after it
is still "won" and counted (it clears the spot) but coach.peekpool.kept does not count it clean: it rests no spot.

The self-test stages two held reps (any gun, limit TEST_HELD_S, the bot playing me fires as its gun does, "test_held"):
a win (counted unless hinted or below the top stage, as any win: it follows the staged slow and no_followup losses,
so it is often hinted), then a loss (if no killer hit kills him TestHeldDieS after the drop to 1 HP, he dies anyway).
"""
from __future__ import annotations

from coach import peekstage

HELD = "held_auto"
HELD_S = 0.12       # PeekReplay.Held.cs HeldS
TEST_HELD_S = 0.30  # TestHeldS
CZ = "weapon_cz75a"
LOGGED = "every rep logs held_auto (true or false)"
RULE = (f"held_auto was true only for a head hit the bot lived with a next shot within {HELD_S} s (the CZ; "
        f"the staged rep {TEST_HELD_S} s), a CZ rep with such a follow-up was held, a held loss ended {HELD}, "
        "not counted, a held win stayed won")
WON = "the staged held rep was won: still won, held_auto, counted unless hinted or below the top stage"
LOST = f"the staged held rep was lost: {HELD}, not counted"
MANY = (WON, LOST)  # checks lap 1 alone may miss (coach.peektest.MANY_REPS)


def _num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _fair(r: dict) -> bool:
    """One row obeys the rule."""
    f, held = r.get("followup_s"), r.get("held_auto")
    near = _num(f) and f <= (TEST_HELD_S if r.get("test_held") else HELD_S)
    if held is True:
        return _num(r.get("bot_hp_after")) and near
    cz = r.get("weapon") == CZ and not r.get("swapped") and _num(r.get("bot_hp_after")) and _num(f) and f <= HELD_S
    return not cz and r.get("result") != HELD


def _held_loss(r: dict) -> bool:
    return r.get("result") == HELD and r.get("won") is False and r.get("counted") is False and r.get("held_auto") is True


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The held-trigger rule on the self-test's rows."""
    return [(LOGGED, bool(reps) and all(isinstance(r.get("held_auto"), bool) for r in reps)),
            (RULE, bool(reps) and all("held_auto" in r and _fair(r) for r in reps) and all(_held_loss(r) for r in reps if r.get("result") == HELD)),
            (WON, any(r.get("test_held") is True and r.get("held_auto") is True and r.get("result") == "won"
                      and r.get("counted") is (r.get("hint") is not True and peekstage.top(r)) for r in reps)),
            (LOST, any(r.get("test_held") is True and _held_loss(r) for r in reps))]
