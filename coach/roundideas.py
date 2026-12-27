"""The drill side of the round reviews (coach.roundreview): their drill_changes and builds_on for coach.ideas, and
the ideas-only read of a review the phone already read (coach.phonereview), whose text stays.
"""
from __future__ import annotations

import json

from coach import changes as ratedchanges, hudrule, ideas

DRILLS = ("drill_changes: only where his reviews (this one and the earlier ones) keep naming something "
          "a drill should train and does not yet; you may read drills/ and plugins/ to see what the drills do. "
          "At most ONE drill change per pattern (the fault behind the death: died holding a grenade, shot while "
          "moving, ...). When an EARLIER IDEAS one that is accepted or open already trains this round's pattern, "
          "in any words, suggest none for it: add {id: that idea's id, note: what this round adds to it, one "
          "sentence} to builds_on, or leave both out. ")


def prompt(b: dict) -> str:
    """The drill half of roundreview.prompt(), for a review the phone already read (coach.phonereview)."""
    return ("You are kuhy's CS2 coach. He reviewed one round of a match he died in (answers: his pick next to "
            "what the demo shows; note: what he will do instead). He already has his feedback: give only the "
            "drill ideas. " + DRILLS + hudrule.SENTENCE + " Answer with ONE JSON object only, no prose around it, "
            'shaped: {"drill_changes": [{"drill": str, "title": str, "why": str, "change": str}], '
            '"builds_on": [{"id": str, "note": str}]}\n\nROUND REVIEW:\n' + json.dumps(b, default=str))


def add(r: dict, t: dict) -> dict:
    """The drill ideas of review `r`, read on the phone: its text stays, only drill_changes and builds_on come."""
    from coach import gui_data as G, roundreview as R, sessionreview as S
    i = r["id"]
    prior = ideas.earlier(S.load(), S._done(), skip=i)
    a = S.ask(prompt(R.brief(r, [o for o in t["reviews"] if o is not r]))
              + ideas.context(prior) + ratedchanges.rejected())
    if a is None:
        S.failed(i, "Round review", S.WHY["error"])
    with R.locked():
        t = R._tracker()
        r = R._find(t, i)
        if r is None:
            return {}
        fb = r["feedback"]
        fb.pop("ideas_due", None)
        if a is None:
            fb["ideas_error"] = S.WHY["error"]
        else:
            prior = ideas.earlier(S.load(), S._done(), skip=i)
            new = ideas.dedupe([c for c in a.get("drill_changes") or [] if isinstance(c, dict)], prior)
            fb |= {"drill_changes": [c | {"id": f"{i}-{n}"} for n, c in enumerate(new)],
                   "builds_on": R._builds(a.get("builds_on"), prior)}
        G.save_tracker(t)
    return fb


def changes(skip: str | None = None) -> list[dict]:
    """The drill changes of his round reviews (review `skip` left out), oldest first."""
    from coach import roundreview as R
    return [c for r in R._tracker().get("reviews") or [] if r.get("id") != skip
            for c in (r.get("feedback") or {}).get("drill_changes") or []]


def also(todo: list[dict]) -> list[dict]:
    """The ideas `todo`, each with what later round reviews add to it (their builds_on) as "also", oldest first."""
    from coach import roundreview as R
    add: dict[str, list[str]] = {}
    for r in R._tracker().get("reviews") or []:
        for b in (r.get("feedback") or {}).get("builds_on") or []:
            add.setdefault(b.get("id"), []).append(
                f"round review {r.get('id')} ({r.get('date')}, round {r.get('round')}): {b.get('note')}")
    return [c | {"also": add[c["id"]]} if c.get("id") in add else c for c in todo]
