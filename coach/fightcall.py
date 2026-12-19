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
    None                     his own call

A missed trade has no alive count or HP of his (no question); a round's buy (coach.roundkinds.ROUND) is no fight.
"""
from __future__ import annotations

from coach.duels import TRACE_S
from coach.economy import DOWN, FULL

Q = "Should you have taken this fight?"
OPTIONS = ["Yes", "No: hold or fall back", "No: save"]
LOW_HP = 40
LOST = "in a round you lost"  # coach.economy's save reason: a report from before flags carried "won"


def won(flag: dict) -> bool | None:
    """His side won the round (None: not known); an old report's flag only says so in the save reason."""
    if flag.get("won") is not None:
        return bool(flag["won"])
    return False if any(LOST in str(w) for w in [flag.get("why"), *(flag.get("also") or [])]) else None


def question(flag: dict, hp: int | None) -> dict | None:
    """The question for flagged death `flag`, `hp` his health at the start of its duel's trace; None without any fact."""
    eco = flag.get("eco") or {}
    us, them = ((eco.get("alive") or [None, None]) + [None, None])[:2]
    us = None if us is None else us + 1
    gear, w = eco.get("gear"), won(flag)
    if us is None or them is None:
        us = them = None
    if us is None and hp is None:
        return None
    answer, why = None, []
    if us is not None:
        why.append(f"{us} v {them}")
    if hp is not None:
        why.append(f"{hp} HP")
    if w is False and (gear or 0) >= FULL and us is not None and them - us >= DOWN:
        answer, why = 2, [f"{us} v {them}", f"${gear} of gear in a round you lost"]
    elif us is not None and us > them or hp is not None and hp < LOW_HP:
        answer = 1
    parts = ([f"a tick before you died it was {us} of you against {them}"] if us is not None else []) \
        + ([f"you had {hp} HP {TRACE_S:g} s before you died"] if hp is not None else []) \
        + ([f"you carried ${gear} of gear (a rifle and armor cost about ${FULL})"] if gear is not None else []) \
        + [{True: "your team won the round", False: "your team lost the round", None: "the round's result is not known"}[w]]
    hint = "; ".join(parts)
    return {"q": Q, "options": OPTIONS, "answer": answer, "why": ", ".join(why), "jump": 0,
            "hint": hint[0].upper() + hint[1:] + f". Hold with more men or under {LOW_HP} HP; save a full buy {DOWN} or more down"}


def first(flag: dict, hp: int | None, questions: list[dict]) -> None:
    """Put the question first in `questions` (in place) when the demo has a fact for it."""
    if q := question(flag, hp):
        questions.insert(0, q)
