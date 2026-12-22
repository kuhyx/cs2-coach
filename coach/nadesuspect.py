"""Lineups whose target may be off (review 1797593309: misses with an empty why, the angles within
0.5°, on the ring, the jump and the button right, yet off: spot 14 at 118 and 126 u, spot 39 at
153, spot 34 at 312; the book's targets are cs2util's bursts, 94 to 151 u from the throw formula's).

A book lineup is "target_suspect" once 2+ of his throws there with an empty why (the plugin's
Spot.Why found nothing wrong, Release.cs; a why of only the old unmeasured speed part, "up 149
u/s, the lineup's 280", counts as empty: coach.nadevz) burst within NEAR of each other but off its ring
(more than its radius from its target), never a throw that bounced back off the wall in front of
him (result "bounced", the plugin's Bounce.cs: the wall stopped it, not the target), and never one
he has landed within NEAR of its target (reached()): his own throws found it there. Only throws
at its current target count: a row's "dist" was measured from the target of its day, so one
whose burst is not that far from today's target was thrown at another one (tools/peekserver/nadecal.py staged it again since). The plugin shows
it on the HUD and its throws do not count (the row's "suspect": coach.nadedrill.score and
coach.nadeplan.stage leave them out) until nadecal stages its target again.

nadecal stages it at his own bursts (burst()), never at the test server's: that throws CS:GO's
formula, 94 to 151 u off cs2util's real bursts, so it would swap one wrong target for another.
Only his misses logged with their release (Release.cs's "vz": the jump's timing and the button
checked too) confirm a target; with fewer than 2 of them together the lineup stays suspect.
"""
from __future__ import annotations

import math
import statistics

from coach import nadeexact, nadevz

NEAR = 20.0   # units: bursts this close are the same throw, his hands repeating it
SAME = 1.0    # units: a row's dist this close to its burst's distance from today's target: thrown at it


def clean(s: dict, rows: list[dict]) -> list[dict]:
    """His misses at `s`'s current target with nothing wrong in their why."""
    out = []
    for r in rows:
        land, dist = r.get("land"), r.get("dist")
        if r.get("label") != s.get("label") or not nadevz.empty(r.get("why")) or r.get("landed") is not False or r.get("result") == "bounced" \
                or not isinstance(land, list) or len(land) != 3 or not isinstance(dist, (int, float)):
            continue
        if dist > s["radius"] and abs(math.dist(land, s["land"]) - dist) <= SAME:
            out.append(r)
    return out


def reached(s: dict, rows: list[dict]) -> bool:
    """One of his throws at `s`'s current target landed within NEAR of it: the target is where his
    throws burst, not off (review 1797683317: the T spawn Long smoke's 4 misses with only the old
    speed part in their why burst together 115 u off, its 10 landed ones 1 to 14 u from it)."""
    return any(r.get("label") == s.get("label") and r.get("landed") is True and isinstance(r.get("land"), list)
               and len(r["land"]) == 3 and isinstance(r.get("dist"), (int, float)) and r["dist"] <= NEAR
               and abs(math.dist(r["land"], s["land"]) - r["dist"]) <= SAME for r in rows)


def suspect(s: dict, rows: list[dict]) -> bool:
    ms = clean(s, rows)
    return not reached(s, rows) and any(math.dist(a["land"], b["land"]) <= NEAR for i, a in enumerate(ms) for b in ms[i + 1:])


def mark(pick: list[dict], rows: list[dict]) -> list[dict]:
    """A session's spots, each book lineup with its "target_suspect", each jumpthrow with his landed
    speed range up once known (coach.nadevz "vz_ok"), each with his first exact landing once known
    (coach.nadeexact "exact_land")."""
    return nadeexact.mark(nadevz.mark([{**s, "target_suspect": suspect(s, rows)} if s.get("source") == "book" else s for s in pick], rows), rows)


def burst(s: dict, rows: list[dict]) -> list[float] | None:
    """Where his own throws of `s` burst: the mean of the most of his clean misses at its target,
    logged with their release, within NEAR of one of them; None with fewer than 2."""
    ms = [r for r in clean(s, rows) if "vz" in r]
    best = max(([b for b in ms if math.dist(a["land"], b["land"]) <= NEAR] for a in ms), key=len, default=[])
    return [round(statistics.fmean(r["land"][i] for r in best), 1) for i in range(3)] if len(best) >= 2 else None


def restage(ss: list[dict], rows: list[dict]) -> dict[str, list[float] | None]:
    """The suspect book lineups' labels -> his burst there (burst()), nadecal's new target; None: none yet."""
    return {s["label"]: burst(s, rows) for s in ss if s.get("source") == "book" and suspect(s, rows)}
