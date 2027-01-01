"""Where his first bullet went at long range (plugins/PeekReplay/PeekReplay.FirstOff.cs), [1797684756-3].

Review 1797684756: on spot 7 (about 1400 u) the bursts missed (spray_miss twice, 26 damage once) and he never
learned where the first bullet went. Ports the strafe drill's first bullet (idea 1797518682-4, which only names
the hitgroup). From a first shot LONG_U (1200 u; a rifle's from MID_U, 400 u: coach.peekearly, idea 1797710777-3) or more from the bot's head, the plugin takes the line the
bullet flew (his eye to its first bullet_impact: spread and recoil in it) and where it passed the head: "first_off"
[up, left] in units (+ up: over the head, + left: left of it), "first_dist" on every rep with a shot, and "first_avg"
[up, left, reps]: the spot's mean over this session and map so far. HUD budget: no new line: a rep with no hit at
all ("lost", "spray_miss", "timeout_missed") says it in its own headline ("LOST, first bullet 9 u HIGH, 4 u LEFT"),
and that wins over the height bias of idea 1797684198-3 (coach.peekbias) when both apply: it is this rep's own
bullet, in both directions, and at 1400 u that bias (his crosshair at first sight, before he aimed) is a degree of 25 u.

The one big word and number is the bigger of the two errors with its own word, "RIGHT 13" ([1798832836-5]: a bullet
0.2 u low and 12.8 u right read "LOW 0"); both stay on the console line and in the row.

checks() is the e2e's (its plugin traces from any distance: TEST_LONG_U): a rep with a shot logs its distance, a
traced one logs where the bullet passed, and the mean is the rows' running mean. Not a wrong_target rep
(coach.peekother): it ends on the shot itself, before its bullet_impact, and that bullet was at the other enemy.
"""
from __future__ import annotations

import re

from coach import peekatother
from coach.peekpool import AWAY

LONG_U = 1200.0   # PeekReplay.FirstOff.cs FirstOffLong
TEST_LONG_U = 0.0  # the self-test traces every first shot
TOL = 0.11         # the plugin rounds to 0.1
WORDS = {"lost": "LOST", "spray_miss": "BURST MISSED", "timeout_missed": "TIME"}

LOGGED = "every rep with a shot logs first_dist, and a first shot from far enough logs where its bullet passed the head"
RUNNING = "each rep's first_avg is the mean first_off of its spot's reps so far"


def _num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def told(off: list[float] | None, result: str, hits: int) -> str | None:
    """The headline of a rep with no hit once its first bullet is traced, else None."""
    if hits > 0 or not off or result not in WORDS:
        return None
    up, left = off
    return f"{WORDS[result]}, first bullet {abs(up):.0f} u {'HIGH' if up >= 0 else 'LOW'}, {abs(left):.0f} u {'LEFT' if left >= 0 else 'RIGHT'}"


BIGGER = "the HUD's first bullet number is the bigger of its two errors, with that error's word, never 0"
BIG = re.compile(r"(HIGH|LOW|LEFT|RIGHT) (\d+)")  # a whole number with no unit: only the first bullet's


def bigger(r: dict) -> bool:
    """A rep row whose HUD result is the first bullet's (PeekReplay.FirstOff.cs FirstOffWord, [1798832836-5]) names the
    larger of first_off's two values (either on a tie)."""
    m = BIG.fullmatch(str(r.get("hud_result")))
    if m is None:
        return True
    if not traced(r) or int(m[2]) == 0:
        return False
    up, left = r["first_off"]
    size = max(abs(up), abs(left))
    words = [w for w, v in (("HIGH" if up >= 0 else "LOW", up), ("LEFT" if left >= 0 else "RIGHT", left)) if abs(v) == size]
    return m[1] in words and abs(int(m[2]) - size) <= 0.5


def traced(r: dict) -> bool:
    off = r.get("first_off")
    return isinstance(off, list) and len(off) == 2 and all(map(_num, off))


def running(reps: list[dict]) -> list[list[float] | None]:
    """The first_avg each rep should log, in order: [up, left, n] of its (session, map, label) so far, None without a
    trace or for a bullet at the other enemy (idea 1797867216-4)."""
    by: dict[tuple, list[list[float]]] = {}
    out: list[list[float] | None] = []
    for r in reps:
        v = by.setdefault((r.get("session"), r.get("map"), r.get("label")), [])
        if traced(r) and r.get("first_target") != "other":  # a bullet at the other enemy (coach.peekatother)
            v.append(r["first_off"])
            out.append([round(sum(o[0] for o in v) / len(v), 1), round(sum(o[1] for o in v) / len(v), 1), len(v)])
        else:
            out.append(None)
    return out


def _logged(r: dict, limit: float) -> bool:
    d = r.get("first_dist")
    if not r.get("shots"):
        return d is None and r.get("first_off") is None
    if not _num(d):
        return False
    if r.get("trigger_on") == "killer":  # the bullet at the other enemy (coach.peektrigger)
        return r.get("first_off") is None
    if d < limit or (r.get("result") == "wrong_target" and r.get("first_off") is None):
        return r.get("first_off") is None
    return traced(r) and all(abs(v) <= d for v in r["first_off"])


def _same(got: object, want: list[float] | None) -> bool:
    if want is None:
        return got is None
    return isinstance(got, list) and len(got) == 3 and all(map(_num, got)) and got[2] == want[2] \
        and abs(got[0] - want[0]) <= TOL and abs(got[1] - want[1]) <= TOL


def checks(rows: list[dict], limit: float = TEST_LONG_U) -> list[tuple[str, bool]]:
    reps = [r for r in rows if "result" in r and r.get("result") not in AWAY]
    return [(LOGGED, bool(reps) and any(traced(r) for r in reps) and all(_logged(r, limit) for r in reps)),
            (RUNNING, bool(reps) and all(_same(r.get("first_avg"), w) for r, w in zip(reps, running(reps)))),
            (BIGGER, bool(reps) and all(map(bigger, reps))),
            *peekatother.checks(reps)]
