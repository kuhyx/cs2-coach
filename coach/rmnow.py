"""The spray rung to do now, as the app's one big line while a spray session runs (idea 1797797687-0).

Review 1797797687: he ran mode 1, then mode 1 dot 1, then mode 2 dot 3, all at 50%, while the
ladder starts each bullet time at mode 3 dot 3 with impacts on. The coach window beside the game
(the app's Today page) showed only small text, and no rung was ever logged, so the ladder's
pointer was a guess. While the spray ladder's session runs, the live session the app gets carries
"rung": the rung to do now as one sentence ("AK 50%: mode 3, dot 3, impacts on."), from this
session's measured clears (Recoil Master's chat lines, coach.rmladder) or the saved pointer
(coach.rmgun), and "ask_rung": True while the pointer was never set (no save, no logged rung), so
the app asks once for the highest rung he cleared. His answer (the "rung" action) sets each gun's
pointer, the guns in order, 60 rungs each, and the ladder starts there.
"""
from __future__ import annotations

from coach import rmgun
from coach import rmladder as R


def _drill(p: dict, drill: object) -> dict | None:
    return next((d for d in p.get("drills") or [] if d.get("id") == drill and d.get("metric") == "rungs_cleared"), None)


def live(a: dict | None, p: dict) -> dict | None:
    """The live session with the spray ladder's rung to do now (unchanged for other drills)."""
    if not a or not (d := _drill(p, a.get("drill"))):
        return a
    lg = (a.get("evidence") or {}).get("log") or {}
    cl = lg.get("ladder") or rmgun.load(d)
    from coach import rmstall  # a stalled rung: one bullet time down (idea 1797797687-3)
    return a | {"rung": rmstall.line(lg) or rmgun.sentence(cl) or "Every rung cleared.", "ask_rung": not rmgun.known(d)}


def set_rung(p: dict, n: int) -> None:
    """His highest cleared rung (0..180) as each gun's pointer: AK-47's 60 first, then M4A4, then
    M4A1-S. KeyError when the plan has no spray ladder."""
    ds = [d for d in p.get("drills") or [] if d.get("metric") == "rungs_cleared"]
    if not ds:
        raise KeyError("rungs_cleared")
    cl = {g: max(0, min(R.PER, n - i * R.PER)) for i, (g, _) in enumerate(R.GUNS)}
    rmgun.save(ds[0], {"log": {"ladder": cl}})
