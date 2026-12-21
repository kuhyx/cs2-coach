"""The rotation: which drill a rotation day gets (split from coach/today.py, the size cap).

A weekday owned by a weekly drill is not a rotation day; the others take turns."""
from __future__ import annotations

from datetime import date, timedelta


def rotation_index(start: date, day: date, fixed: set[int]) -> int:
    """How many rotation days (weekdays not in `fixed`) lie between `start` and `day`."""
    days = max(0, (day - start).days)
    rest = sum((start + timedelta(days=k)).weekday() not in fixed for k in range(days % 7))
    return days // 7 * (7 - len(fixed)) + rest


def turn(plan: dict, sessions: list[dict], day: date, turns: list[dict], fixed: set[int]) -> dict:
    """`day`'s drill in the rotation. A day played ahead took drill X from X's own turn: that turn (the
    one nearest it, within a lap) gets the drill the day played ahead pushed out, so no drill shows
    twice in a lap and none drops out (kuhy, 2026-12-19: "why do I have Trade your mate TWICE on
    Tuesday 22 December and Wednesday 23 December?": 21' of it played ahead for Tuesday, Mollies'
    turn, and Wednesday was Trade's own)."""
    start, n = date.fromisoformat(plan["start_date"]), len(turns)
    # n a multiple of the rotation days a week: each drill would keep its weekday (and its
    # length) forever, so each lap moves on one
    def at(r: int) -> int:
        return (r + (r // n if n % (7 - len(fixed)) == 0 else 0)) % n
    ids = [t["id"] for t in turns]
    r = rotation_index(start, day, fixed)
    swaps = {}  # rotation index -> drill index it gets
    for s in sessions:
        p = date.fromisoformat(s["for"]) if s.get("for") else None
        if p is None or p.weekday() in fixed or s.get("drill") not in ids or p == day:
            continue
        rp, x = rotation_index(start, p, fixed), ids.index(s["drill"])
        near = [q for q in range(max(0, rp - n + 1), rp + n) if at(q) == x and q != rp]
        if at(rp) != x and near:
            swaps[min(near, key=lambda q: (abs(q - rp), -q))] = at(rp)
    i = swaps.get(r, at(r))
    return turns[i]
