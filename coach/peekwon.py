"""The peek drill's gate metric: head-first WINS, not head-first hits (review 1797710335).

Review 1797710335: 6 of the 41 "head first" reps were deaths (an 88 head hit, the bot on 12 HP, he dead). They
carried head_first_pct to 60.6 %; the head-first wins that counted were 27 of 66 (41 %). The gate (drills/drill/
peeks.json, target 55) reads head_first_won_pct: of every rep on a spot's top stage (the reps head_first_pct is
over), the share he WON with the first hit on the head, or with an AWP or Scout shot that killed at once, the first
shot not on the move (no won_moving). The one-shot kill, [1798884374-0] (review 1798884374: 14 of 18 AWP duels at
Long A won with one bullet, the gate gave them 0 of 18, under the floor of every session with 4+ such reps; kuhy,
2026-12-18: an AWP must not need the head). head_first_pct (head hits only)
stays as information; the coach's report line (line()) says both, "head first 61 %, head-first wins 41 %".

head_first_won(r) is the one rule for a rep; the old rows of a rep with the dropped hint's marks on count like any
other (idea 1798878101-0). The per-spot floor (coach.peekfloor: a spot with 4+ reps under 34 % holds the
metric at CAP too) follows it. A first-shot-on-the-move share past peekreplay.MOVING_MAX holds the metric at CAP,
under the gate, as it holds head_first_pct at peekreplay.HEAD_CAP.
"""
from __future__ import annotations

from coach import peekfloor, peekreplay, peekstage
from coach.peekexpose import SNIPERS

TARGET = 55            # drills/drill/peeks.json
CAP = 54.9             # head_first_won_pct while too many first shots moved: under the gate


def head_first_won(r: dict) -> bool:
    """The rep was won with the first hit on the head, or by an AWP or Scout one-shot kill ("one_shot"), the first
    shot not on the move."""
    hit = r.get("head_first") or (r.get("one_shot") and r.get("weapon") in SNIPERS)
    return bool(r.get("won") and hit) and r.get("moving") is not True and r["result"] != peekreplay.WON_MOVING


def score(rs: list[dict], wins: list[tuple[float, float]] | None, slack: float, g: dict) -> dict:
    """head_first_won and head_first_won_pct over the top-stage reps inside the windows, `g` being peekreplay.score(rs, ...)."""
    top = [r for r in rs if r.get("result") not in (None, *peekreplay.AWAY) and peekstage.top(r)
           and (wins is None or any(a - slack <= r.get("t", 0) <= b + slack for a, b in wins))]
    n = sum(map(head_first_won, top))
    pct = peekreplay.pct(n, len(top)) if g["reps"] >= peekreplay.MIN_REPS or g["ended"] else None
    if pct is not None and (g["moving_pct"] or 0) > peekreplay.MOVING_MAX:
        pct = min(pct, CAP)
    return {"head_first_won": n} | peekfloor.gate(pct, top, head_first_won)  # the per-spot floor, coach.peekfloor


def line(g: dict) -> str | None:
    """The report line of a session's score `g`: "head first 61 %, head-first wins 41 %", None without either."""
    a, b = g.get("head_first_pct"), g.get("head_first_won_pct")
    if a is None or b is None:
        return None
    return f"head first {a:g} %, head-first wins {b:g} % (the gate: {TARGET} %, an AWP or Scout one-shot kill counts)"
