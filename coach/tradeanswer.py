"""The demo's answer to a missed trade's "Could you trade him?" (coach.roundguide).

The plan reports/review-plan-2026-12-19.md (his 21 round reviews): the answer was "Yes: close and in sight" in
code, every time, and he disputed it in 6 rounds (D2a round 1: the killer up on short, two enemies on him; 411
round 19: a wall and another height). Now it comes from the chance's data (coach.trades, coach.tradebusy), checked
in this order:

    no line of sight             seen_s None: neither he nor the killer ever had the other spotted;
    busy or on another level     a closer enemy in sight (busy >= 1), or the killer more than LEVEL_DZ (coach.tradebusy)
                                 above or below him (killer_dz);
    too far                      the killer past TOO_FAR (coach.tradeband.FAR: the trade drill's farthest band);
    yes                          else.

A chance from before coach.tradebusy has no busy / killer_dz: those count as 0. coach.deathkinds flags only
chances with a seen_s and leaves the busy ones with a far killer out (coach.tradebusy.not_trade), so on a flag "busy" is
mostly the killer on another level or a closer enemy with the killer within coach.tradebusy.BUSY_DIST.
"""
from __future__ import annotations

from coach.tradebusy import LEVEL_DZ
from coach.tradeband import FAR as TOO_FAR

OPTIONS = ["Yes: close and in sight", "No: too far", "No: no line of sight", "No: busy or on another level"]
YES, FAR, NO_SIGHT, BUSY = range(4)
SAME = 0.1                     # s: in sight this soon is at once (coach.roundguide.SAME)


def _num(v: object) -> float:
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else 0.0


def level(dz: float) -> str:
    """'120 u above you' / '120 u below you'."""
    return f"{abs(dz):.0f} u {'above' if dz > 0 else 'below'} you"


def answer(c: dict) -> tuple[int, str]:
    """The option's index into OPTIONS and why, for chance `c`."""
    seen, busy, dz, kd = c.get("seen_s"), int(_num(c.get("busy"))), _num(c.get("killer_dz")), c.get("killer_dist")
    if seen is None:
        return NO_SIGHT, "neither of you ever had the other in sight (a wall, a smoke or another level)"
    if busy or abs(dz) > LEVEL_DZ:
        parts = ([f"{busy} other {'enemy' if busy == 1 else 'enemies'} nearer you in sight"] if busy else []) + (
            [f"his killer {level(dz)}"] if abs(dz) > LEVEL_DZ else [])
        return BUSY, "; ".join(parts)
    if _num(kd) > TOO_FAR:
        return FAR, f"his killer {kd} u from you, past {TOO_FAR:.0f} u"
    when = f"in sight {seen:.1f} s after" if seen >= SAME else "in sight at once"
    return YES, f"{c.get('dist')} u from his body, the killer {kd} u off and {when}"
