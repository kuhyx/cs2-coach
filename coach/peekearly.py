"""The first bullet from 400 u, and a shot before the head showed (plugins/PeekReplay/PeekReplay.Early.cs), [1797710777-3].

Review 1797710777: on spot 4 at 575 to 590 u he missed 4 of 4 bullets in 2 reps; one first shot came 0.13 s before
the bot was visible, the other 0.205 s after sight with the crosshair up and right of the head. Idea 1797684756-3
(coach.peekfirstoff) traced the first bullet only from 1200 u, so these misses got no fix. Now:
- a rifle's first bullet is traced from MID_U (400 u), a pistol's from coach.peekfirstoff.LONG_U (1200 u): the rows'
  first_off, and first_avg, the spot's running mean, which the review's line names a bias per spot from;
- every row logs "early_s": sight_gt less shot_gt when his first shot came more than MIN_S before his first sight of
  the head and at most MAX_S (a shot seconds before the sight was fired at something else), else null;
- HUD budget: no new line, no flash. A rep with no hit at all ("lost", "spray_miss", "timeout_missed") whose first shot
  was early says "SHOT 0.13 s BEFORE HE SHOWED: wait for the head" in place of its headline (the bullet flew at a head
  that was not there, so its offset says nothing); the others keep the first-bullet headline of coach.peekfirstoff.
"""
from __future__ import annotations

from coach.peekpool import AWAY

MID_U = 400.0   # PeekReplay.Early.cs FirstOffMid
MIN_S = 0.03    # EarlyMinS
MAX_S = 1.0     # EarlyMaxS
TOL = 0.011     # the rows hold game times to 3 places, early_s to 2
WORDS = ("lost", "spray_miss", "timeout_missed")
LOGGED = "every rep logs early_s: his first sight less his first shot when the shot came first (over 0.03 s, up to 1 s), else null"
SIGNIFICANT_U = 3.0  # a spot's mean first bullet this far off is a bias worth naming


def _num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def early_s(sight: object, shot: object) -> float | None:
    """How long his first shot came before his first sight of the head, None if it did not (or was not at him)."""
    if not (_num(sight) and _num(shot)):
        return None
    gap = sight - shot  # type: ignore[operator]
    return round(gap, 2) if MIN_S < gap <= MAX_S else None


def told(early: float | None, result: str, hits: int) -> str | None:
    """The headline of a rep with no hit at all whose first shot was early, else None."""
    if hits > 0 or early is None or result not in WORDS:
        return None
    return f"SHOT {early:.2f} s BEFORE HE SHOWED: wait for the head"


def _logged(r: dict) -> bool:
    if "early_s" not in r:
        return False
    shot = None if r.get("trigger_on") == "killer" else r.get("shot_gt")  # at the other man: never "early"
    want, got = early_s(r.get("sight_gt"), shot), r["early_s"]
    return got is None if want is None else _num(got) and abs(got - want) <= TOL


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    return [(LOGGED, bool(reps) and all(map(_logged, reps)))]


def line(rows: list[dict]) -> str:
    """The review's fact: each spot's mean first bullet, where it is a bias, and the spots he shot early on."""
    avg: dict[str, list] = {}
    early: dict[str, int] = {}
    for r in rows:
        if "result" not in r or r["result"] in AWAY:
            continue
        label = str(r.get("label") or "?")
        a = r.get("first_avg")
        if isinstance(a, list) and len(a) == 3 and all(map(_num, a)):
            avg[label] = a
        if _num(r.get("early_s")):
            early[label] = early.get(label, 0) + 1
    bias = [f"{k} {abs(u):.0f} u {'HIGH' if u >= 0 else 'LOW'}, {abs(lf):.0f} u {'LEFT' if lf >= 0 else 'RIGHT'} ({n} reps)"
            for k, (u, lf, n) in sorted(avg.items()) if n >= 2 and max(abs(u), abs(lf)) >= SIGNIFICANT_U]
    shot = [f"{k} x{n}" for k, n in sorted(early.items())]
    return "; ".join(p for p in (
        "first bullet, mean per spot: " + ", ".join(bias) if bias else "",
        "shot before the head showed: " + ", ".join(shot) if shot else "") if p)
