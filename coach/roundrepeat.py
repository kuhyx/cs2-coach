"""A kind he already reads right asks one question first (plan reports/review-plan-2026-12-19.md, R2: his 5
"moving" rounds, 411 r6, r14, r16, r17 and D2a r7, all said "should have stopped" and took 36-44 s each; the time
is better spent on the kinds he misreads).

From the NTH flag of one kind in a plan week (Mon..Sun, by the match's played day) on, once he reviewed a flag of
that kind that week and Claude's read agreed (right()), the flag gets "repeat_of" and its guide a "confirm": "Same
as round X? Yes / No". Yes saves the review with his earlier note and that answer and skips the rest; No opens the
full guide (the app's review page, app/lib/screens/round_confirm.dart). It is worked out when the state is served
(coach.gui_data.state): it hangs on reviews he writes after the match was flagged (coach.matchflags).

    flag["repeat_of"] = {"id": the review, "match", "round"}
    guide["confirm"] = {"q", "options": ["Yes", "No"], "of": the review's id, "earlier": his note then,
                        "read": Claude's read of it, "note": the note a Yes saves}
"""
from __future__ import annotations

from collections import Counter
from datetime import date

from coach import roundreview, weekhours
from coach.verdict import map_name

NTH = 3  # the first flag of a week's kind that asks only "Same as round X?"
ASK = "Same"  # also opens the "Same as round 3?" of older saved reviews
# how Claude's reads open when they agree with his ("Fair", "Partly right" and the rest do not)
RIGHT = ("correct", "good read", "your read is right", "right", "mostly right", "mostly correct")


def quick(r: dict) -> bool:
    """Review `r` was a Yes to a confirm, not a full review (a No went on to the whole guide)."""
    return any(str(a.get("q") or "").startswith(ASK) and a.get("pick") == "Yes" for a in r.get("answers") or [])


def right(r: dict) -> bool:
    """A full review whose read Claude agreed with, and none of his picks against the demo's."""
    fb = roundreview.coach_read(r)
    return (fb.get("status") == "done" and str(fb.get("read") or "").strip().lower().startswith(RIGHT)
            and not quick(r) and all(roundreview.verdict(a) != "wrong" for a in r.get("answers") or []))


def _flag(m: dict, r: dict) -> dict | None:
    """The flag of match `m` review `r` is of: by tick, else by round (coach.roundreview.flag_of)."""
    flags = m.get("flagged_rounds") or []
    return next((f for f in flags if f.get("tick") == r.get("tick")), None) or next(
        (f for f in flags if r.get("round") and f.get("round") == r.get("round")), None)


def _week(m: dict) -> date:
    return weekhours.week_start({}, date.fromtimestamp(m["_played"]))


def mark(matches: list[dict], reviews: list[dict]) -> None:
    """Marks the repeats among `matches` (with "_id", "_played", "_date"; played first) from his round `reviews`."""
    by_id = {m["_id"]: m for m in matches}
    reviewed: set[int] = set()
    base: dict[tuple[date, str], list[tuple[dict, dict, dict]]] = {}  # (week, kind) -> (review, match, flag)
    for r in reviews:
        m = by_id.get(str(r.get("match")))
        f = _flag(m, r) if m else None
        if f is None:
            continue
        reviewed.add(id(f))
        if f.get("kind") and right(r):
            base.setdefault((_week(m), f["kind"]), []).append((r, m, f))
    seen: Counter = Counter()
    for m in matches:
        for f in sorted(m.get("flagged_rounds") or [], key=lambda f: f.get("tick") or 0):
            if not f.get("kind"):
                continue
            key = (_week(m), f["kind"])
            seen[key] += 1
            of = base.get(key)
            if seen[key] < NTH or not of or id(f) in reviewed:  # reopened: the full guide again
                continue
            r, bm, bf = of[-1]  # his latest
            n = bf.get("round")
            f["repeat_of"] = {"id": r.get("id"), "match": bm["_id"], "round": n}
            q = f"{ASK}? r{n}" if bm is m else f"{ASK}? r{n} ({map_name(bm.get('map'))}, {bm.get('_date')})"
            if f.get("guide"):
                note = str(r.get("note") or "")
                f["guide"]["confirm"] = {"q": q, "options": ["Yes", "No"], "of": r.get("id"), "earlier": note,
                                         "read": str((r.get("feedback") or {}).get("read") or ""),
                                         "note": q.replace("?", "", 1) + f": {note}"}
