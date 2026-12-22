"""The call before the aim: "Should you have taken this fight?" (plan reports/review-plan-2026-12-19.md, R5/P4).

He reviewed the aim, not the decision: D2a r5 (1 v 5 with $7850 of gear), r9 (1 v 3 vs an AWP), r18 (5 v 2
at 34 HP), Mirage r19 (5 v 1), r12 (6 HP; counts here count him in). Every death kind's guide (coach.roundguide) now asks this
first, with the facts in its hint: how many were alive on each side a tick before he died (coach.economy's
"alive": [his mates, the enemies]), his HP 4 s before he died (the start of coach.duels' trace), his gear's value and how
the round ended. The demo's answer, in this order:

    "No: save"               the round was lost, he carried a full buy (economy.FULL) and was DOWN 2 or more
                             (coach.economy's save rule: that gun was his next buy)
    "No: hold or fall back"  his side had more alive (the plan: "With more men, or low HP, he should hold the
                             spot"), or he had under LOW_HP
    None                     his own call; also when the only reason for the No above is more men alive, he had
                             LOW_HP or more and he was holding (plan reports/review-plan-2026-12-22.md, F3: Mirage
                             r9, D2a r12, he was holding, which "hold" allows): the why asks how he held
                             ("was cover one step back, or a mate on the angle?")

Holding (moved()): in the HOLD_S before the killer's first shot (the death without one) he got less than HOLD_U
toward the killer or across his line from where he stood; backing away from him is no peek (Mirage r9 backed
115 u away facing him). A peek or a push with more men (411 r1: 281 u in) stays No.

A missed trade has no alive count or HP of his (no question); a round's buy (coach.roundkinds.ROUND) is no fight.
"""
from __future__ import annotations

import math

from coach.duels import TRACE_S
from coach.economy import DOWN, FULL

Q = "Should you have taken this fight?"
OPTIONS = ["Yes", "No: hold or fall back", "No: save"]
LOW_HP = 40
HOLD_S, HOLD_U = 3.0, 64      # s before the killer's first shot; u toward him or sideways: under it he held
ASK = "you were holding: was cover one step back, or a mate on the angle?"
LOST = "in a round you lost"  # coach.economy's save reason: a report from before flags carried "won"


def won(flag: dict) -> bool | None:
    """His side won the round (None: not known); an old report's flag only says so in the save reason."""
    if flag.get("won") is not None:
        return bool(flag["won"])
    return False if any(LOST in str(w) for w in [flag.get("why"), *(flag.get("also") or [])]) else None


def moved(trace: dict | None) -> int | None:
    """How far (u) he got toward the killer or across his line in the HOLD_S before the killer's first shot (the
    death without one), from where he stood then; None without 2 frames there."""
    tr = trace or {}
    end = min(tr.get("killer_shots") or [0.0])
    fr = [f for f in tr.get("frames") or [] if end - HOLD_S <= f["t"] <= end and f.get("me") and f.get("killer")]
    if len(fr) < 2:
        return None
    (x0, y0), (kx, ky) = fr[0]["me"][:2], fr[-1]["killer"][:2]
    n = math.hypot(kx - x0, ky - y0) or 1.0
    ux, uy = (kx - x0) / n, (ky - y0) / n
    return round(max(math.hypot(max(dx * ux + dy * uy, 0.0), dx * uy - dy * ux)
                     for dx, dy in ((f["me"][0] - x0, f["me"][1] - y0) for f in fr)))


def question(flag: dict, hp: int | None, trace: dict | None = None) -> dict | None:
    """The question for flagged death `flag`, `hp` his health at the start of its duel's trace (`trace`: that duel's
    coach.duels trace, for moved()); None without any fact."""
    eco = flag.get("eco") or {}
    us, them = ((eco.get("alive") or [None, None]) + [None, None])[:2]
    us = None if us is None else us + 1
    gear, w = eco.get("gear"), won(flag)
    if us is None or them is None:
        us = them = None
    if us is None and hp is None:
        return None
    answer, why, m = None, [], moved(trace)
    held = m is not None and m < HOLD_U
    if us is not None:
        why.append(f"{us} v {them}")
    if hp is not None:
        why.append(f"{hp} HP")
    if w is False and (gear or 0) >= FULL and us is not None and them - us >= DOWN:
        answer, why = 2, [f"{us} v {them}", f"${gear} of gear in a round you lost"]
    elif hp is not None and hp < LOW_HP:
        answer = 1
    elif us is not None and us > them:
        answer, why = (None, [*why, ASK]) if held and hp is not None else (1, why)
    parts = ([f"a tick before you died it was {us} of you against {them}"] if us is not None else []) \
        + ([f"you had {hp} HP {TRACE_S:g} s before you died"] if hp is not None else []) \
        + ([f"in the {HOLD_S:g} s before {'his first shot' if (trace or {}).get('killer_shots') else 'you died'}"
            f" you moved {m} u toward him or sideways"
            + ("" if held else ": a peek or a push")] if m is not None else []) \
        + ([f"you carried ${gear} of gear (a rifle and armor cost about ${FULL})"] if gear is not None else []) \
        + [{True: "your team won the round", False: "your team lost the round", None: "the round's result is not known"}[w]]
    hint = "; ".join(parts)
    end = (". With more men a hold is right; check how you held: one step from cover, or a mate on the same angle"
           if ASK in why else f". Hold with more men or under {LOW_HP} HP; save a full buy {DOWN} or more down")
    return {"q": Q, "options": OPTIONS, "answer": answer, "why": ", ".join(why), "jump": 0,
            "hint": hint[0].upper() + hint[1:] + end}


def first(flag: dict, hp: int | None, questions: list[dict], trace: dict | None = None) -> None:
    """Put the question first in `questions` (in place) when the demo has a fact for it."""
    if q := question(flag, hp, trace):
        questions.insert(0, q)
