"""Trade drill: the killer really waits his react time after he saw him (plugins/TradeDrill/TradeDrill.Sight.cs).

Review 1797711430, spot 2, a killer then holding 1 s: he was killed 0.37 s (469), 0.11 s (517), 0.31 s (621) and
0.47 s (627) after saw_s, since that 1 s ran from the cue and out before he saw him. Idea 1797711430-2: every rep's
clock starts at mutual sight, the later of his first sight (saw_s) and the killer's own head trace to him, and every
rep row logs "killer_first_shot_s" (cue to the killer's first weapon_fire; null none). The self-test wants it at least
his react time less TOL_S after saw_s (a shot with no saw_s is a fail). Since review 1798831481 saw_s means on his
screen: the clock is that, or 1 s after the line opened (coach.tradeseen.clock), whichever is first.
"""
from __future__ import annotations

from coach.tradeseen import REACT_S, clock

TOL_S = 0.05         # a tick and the timer's rounding
CHECK = ("every rep logged killer_first_shot_s, and the killer's first shot came at least his react time "
         "after he had him on screen (or 1 s after the line opened), in some rep")


def _num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def waited(r: dict) -> bool:
    """A rep's killer fired no sooner than REACT_S after his clock (a rep with no shot of his: yes)."""
    shot = r.get("killer_first_shot_s")
    return shot is None or (t := clock(r)) is not None and shot - t >= REACT_S - TOL_S


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's: the field on every rep, the wait, and a killer's shot seen."""
    logged = bool(reps) and all("killer_first_shot_s" in r and (r["killer_first_shot_s"] is None or _num(r["killer_first_shot_s"]))
                                for r in reps)
    return [(CHECK, logged and all(waited(r) for r in reps)
             and any(r.get("killer_first_shot_s") is not None for r in reps))]
