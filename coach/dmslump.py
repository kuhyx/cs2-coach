"""Rule deathmatch: deaths in a row without a kill (review 1798639088: four runs of 5 or more
deaths, the longest 11, and nothing told him).

Run reads the session's GSI posts as deaths_t and kills_t do (coach.session_math): only his own posts
count (a post about the player he spectates carries that player's counters), on the live map only. A kill
ends the run; in a post with both a kill and a death the kill comes first, so that death counts 1. A new
map, warmup, gameover, the menu or a falling deaths counter (a new match) end it too; a falling kills
counter alone (a suicide) does not. A death's time is when the view left him, else the post that counted it.

coach.dmdrill.judge keeps rules "slump" (the run now), "slump_t" (its last death) and "slump_runs" (all of
AT or more); the review line lists the runs. On the strip (tools/dmstrip.py) a run of AT or more reads
"SLUMP 5" from the death until his next first shot; the advice goes to his console once a run. The strip
counts its own posts (see), not the coach's 2 s poll: he often fires again within 2 s of a death, so a
polled count would come too late to show. A strip restarted mid-run counts from there.
Light imports only: the strip runs on the system Python.
"""
from __future__ import annotations

from coach import dmdeathcue
from coach.session_math import on_live

AT = 5  # deaths without a kill: a slump
ADVICE = "SLUMP: {} deaths without a kill. Stop running, hold one angle, take one stopped shot."


class Run:
    """The run of deaths without a kill, one GSI post at a time."""

    def __init__(self, a: dict) -> None:
        self.a = a
        self.runs: list[int] = []  # the finished runs of AT or more
        self.n, self.last = 0, 0.0  # the run now, the time of its last death
        self.prev: tuple[int, int, object] | None = None  # kills, deaths, map of his last post
        self.left: float | None = None  # the first post of another player since then
        self.seen: float | None = None  # the newest post's time (see)

    def post(self, s: dict) -> None:
        live = on_live(self.a, s)
        k, d = s.get("kills"), s.get("deaths")
        own = live and s.get("me") and isinstance(k, int) and isinstance(d, int)
        if live and not own:
            self.left = s["t"] if self.left is None else self.left
            return
        new = not live or self.prev is None or s.get("map") != self.prev[2] or d < self.prev[1]
        if new or k > self.prev[0]:
            self.runs += [self.n] if self.n >= AT else []
            self.n = 0
        if not new and d > self.prev[1]:
            self.n += d - self.prev[1]
            self.last = s["t"] if self.left is None else self.left
        self.prev, self.left = (k, d, s.get("map")) if own else None, None


def walk(a: dict, samples: list[dict]) -> tuple[list[int], int, float]:
    """(the finished runs of AT or more, the run now, the time of its last death)."""
    run = Run(a)
    for s in samples:
        run.post(s)
    return run.runs, run.n, run.last


def keep(a: dict, samples: list[dict]) -> dict:
    """rules' "slump", "slump_t" and "slump_runs" (the run now is one of them from AT)."""
    runs, n, last = walk(a, samples)
    return {"slump": n, "slump_t": round(last, 2), "slump_runs": runs + ([n] if n >= AT else [])}


def line(rules: dict) -> str:
    """The review line's part: "; runs of 5+ deaths without a kill: 5, 11", "" with none."""
    if not (runs := rules.get("slump_runs")):
        return ""
    return f"; runs of {AT}+ deaths without a kill: " + ", ".join(map(str, runs))


def see(st: dict, smp: dict) -> str | None:
    """The strip's side: the newest GSI post (may be one already seen) into st["slump"]; the advice
    when a run reaches AT."""
    run = st.get("slump") or st.setdefault("slump", Run({"drill": "dm", "mode": "deathmatch"}))
    if smp["t"] == run.seen:
        return None
    run.seen, before = smp["t"], run.n
    run.post(smp)
    return ADVICE.format(run.n) if before < AT <= run.n else None


def strip(st: dict) -> str | None:
    """While his last death is newer than his last first shot: "SLUMP 5" in a run, else his main fault
    (coach.dmdeathcue); None otherwise."""
    run = st.get("slump")
    if not run or run.last <= st.get("shot_at", 0):
        return None
    return f"SLUMP {run.n}" if run.n >= AT else dmdeathcue.strip(st)
