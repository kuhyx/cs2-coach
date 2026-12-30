"""The spray rung to do now, as the app's one big line while a spray session runs (idea 1797797687-0).

Review 1797797687: he ran mode 1, then mode 1 dot 1, then mode 2 dot 3, all at 50%, while the
ladder starts each bullet time at mode 3 dot 3 with impacts on. The coach window beside the game
(the app's Today page) showed only small text, and no rung was ever logged, so the ladder's
pointer was a guess. While the spray ladder's session runs, the live session the app gets carries
"rung": the rung to do now as one sentence ("AK 50%: mode 3, dot 3, impacts on."), from this
session's measured clears (Recoil Master's chat lines, coach.rmladder) or the saved pointer
(coach.rmgun; at first what his past sprays show, coach.rmpast). It is never asked (kuhy, 2026-12-30).
"""
from __future__ import annotations

from coach import rmclean, rmgun, rmreal, rmshort, rmstall

# What may take the rung line's place: each reads ev["log"] ({} before the first spray) and gives its sentence or
# None; the first that has one is the line. A new reason: its own module's line(), at its place in this order.
LINES = (rmreal.line, rmstall.line, rmshort.line, rmclean.line)


def _drill(p: dict, drill: object) -> dict | None:
    return next((d for d in p.get("drills") or [] if d.get("id") == drill and d.get("metric") == "rungs_cleared"), None)


def live(a: dict | None, p: dict) -> dict | None:
    """The live session with the spray ladder's rung to do now (unchanged for other drills)."""
    if not a or not (d := _drill(p, a.get("drill"))):
        return a
    lg = (a.get("evidence") or {}).get("log") or {}
    cl = lg.get("ladder") or rmgun.load(d)
    now = lg or rmshort.before(cl, rmgun.lengths())  # before the first spray: where he left off
    said = next((s for f in LINES if (s := f(now))), None)
    return a | {"rung": said or rmgun.sentence(cl) or "Cleared."}
