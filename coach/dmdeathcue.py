"""Rule deathmatch: while he is dead the strip names his main fault (review 1798460611: the strip showed only
the last shot, and the fault's line went to the lock's strip or his console, where he does not look in a match).

The words are coach.dmfault.cue's over his last 20 first shots ("Tap A↔D 9/20"), taken from the coach's 2 s
poll (note); a missed poll keeps them. They stand from his death (coach.dmslump's Run.last, the strip's own
GSI posts) until his next first shot, the time he has to read: replayed over 12 of his sessions, a median of
3.6 s over 364 deaths, under 1.5 s in 68. In 200 of 366 such deaths the shot line read "counter" or "still",
so it named no fault at all. With no fault over 15 % the shot line stays.

The wrong gun and SLUMP come first (coach.dmslump.strip), then EMPTY and SPRAY, which stand until his next first
shot too, then the cue. The coach reads his key log up to 5 s behind, so the count can still move while he
reads (in at most 2 of 5 of those deaths, the first word in 1 of 7).
Light imports only: the strip runs on the system Python.
"""
from __future__ import annotations

from coach import dmempty, dmfault, dmspray


def note(st: dict, live: dict | None) -> None:
    """One poll of the coach: st["cue"], his main fault now, None without one."""
    if live:
        rules = (live.get("evidence") or {}).get("rules") or {}
        st["cue"] = dmfault.cue(rules.get("recent")) if live.get("drill") == "dm" else None


def strip(st: dict) -> str | None:
    """Dead, or back without a first shot yet (coach.dmslump.strip asks): his empty click or spray, else his main fault."""
    return dmempty.strip(st) or dmspray.strip(st) or st.get("cue")
