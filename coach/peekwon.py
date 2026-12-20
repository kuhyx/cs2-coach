"""The peek drill's gate metric: head-first WINS, not head-first hits (review 1797710335).

Review 1797710335: 6 of the 41 "head first" reps were deaths (an 88 head hit, the bot on 12 HP, he dead). They
carried head_first_pct to 60.6 %; the head-first wins that counted were 27 of 66 (41 %). The gate (drills/drill/
peeks.json, target 55) reads head_first_won_pct: of every rep on a spot's top stage (the reps head_first_pct is
over), the share he WON with the first hit on the head, the first shot not on the move (no won_moving). head_first_pct
stays as information; the coach's report line (line()) says both, "head first 61 %, head-first wins 41 %".

head_first_won(r) is the one rule for a rep: a win with the hint's marks on (row "hint") stays in the denominator
and never counts in the numerator (idea 1797710777-2; review 1797710777: 73.1 % with 3 hint wins, 61.5 % without);
the review line reports them on their own, "3 hint wins, not counted" (score's "hint_wins"). The per-spot floor (coach.peekfloor: a spot with 4+ reps under 34 % holds the
metric at CAP too) follows it. A first-shot-on-the-move share past peekreplay.MOVING_MAX holds the metric at CAP,
under the gate, as it holds head_first_pct at peekreplay.HEAD_CAP.
"""
from __future__ import annotations

from coach import peekfloor, peekreplay, peekstage

TARGET = 55            # drills/drill/peeks.json
CAP = 54.9             # head_first_won_pct while too many first shots moved: under the gate


def clean_won(r: dict) -> bool:
    """The rep was won with the first hit on the head, the first shot not on the move (a hint or not)."""
    return bool(r.get("won") and r.get("head_first")) and r.get("moving") is not True and r["result"] != peekreplay.WON_MOVING


def head_first_won(r: dict) -> bool:
    """clean_won, and the hint's marks were off: a hinted win stays in the denominator, never in the numerator
    (idea 1797710777-2; Progress ignores hint wins too, and the per-spot floor counts through this)."""
    return clean_won(r) and r.get("hint") is not True


def score(rs: list[dict], wins: list[tuple[float, float]] | None, slack: float, g: dict) -> dict:
    """head_first_won and head_first_won_pct over the top-stage reps inside the windows, `g` being peekreplay.score(rs, ...)."""
    top = [r for r in rs if r.get("result") not in (None, *peekreplay.AWAY) and peekstage.top(r)
           and (wins is None or any(a - slack <= r.get("t", 0) <= b + slack for a, b in wins))]
    n = sum(map(head_first_won, top))
    hinted = sum(clean_won(r) and not head_first_won(r) for r in top)  # head-first wins the marks showed: not counted
    pct = peekreplay.pct(n, len(top)) if g["reps"] >= peekreplay.MIN_REPS or g["ended"] else None
    if pct is not None and (g["moving_pct"] or 0) > peekreplay.MOVING_MAX:
        pct = min(pct, CAP)
    return {"head_first_won": n, "hint_wins": hinted} | peekfloor.gate(pct, top, head_first_won)  # the per-spot floor, coach.peekfloor


def line(g: dict) -> str | None:
    """The report line of a session's score `g`: "head first 61 %, head-first wins 41 %", None without either."""
    a, b = g.get("head_first_pct"), g.get("head_first_won_pct")
    if a is None or b is None:
        return None
    h = g.get("hint_wins")
    return f"head first {a:g} %, head-first wins {b:g} % (the gate: {TARGET} %)" + (f"; {h} hint win{'s' * (h != 1)}, not counted" if h else "")
