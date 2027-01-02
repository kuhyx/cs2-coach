"""The peek drill's varied timing, checked on the self-test's rows (plugins/PeekReplay/PeekReplay.Jitter.cs).

Review 1797597201: every rep replayed the killer's path from its start with the same engage time and
reaction, and his wins at a spot came at near-identical times (3.57 and 3.39 s, 2.61 and 2.71 s): he
learned the replay's timing, not the peek. Once a spot has a counted win, each rep of it is "varied": the
killer's path starts "jitter_s" (EARLY before to LATE after) off the recorded start, he holds still there
"hold_s" (0 to MAX_HOLD) first, and his reaction "react_s" is the recorded one times FAST_X to SLOW_X. A spot
lost twice in a row (LOSSES; Model.cs Progress.Steady) goes back to the replay's own timing (jitter_s and
hold_s 0) until its next counted win, so he can relearn it. Each rep row logs the four.
"""
from __future__ import annotations

from coach.peekreplay import AWAY
from coach.peekswing import HOLD_S as SWING_HOLD_S

EARLY, LATE, MAX_HOLD = 0.5, 0.8, 1.0  # Timing.Early, Late, MaxHold (s)
FAST_X, SLOW_X = 0.7, 1.2              # Timing.FastX, SlowX: his reaction scaled
STEADY_AFTER = 2                       # losses in a row (Model.cs SteadyAfter) that turn a spot's variation off
LOSSES = ("lost", "spray_miss", "pistol_spam", "no_followup", "held_auto", "won_slow_followup", "moved_burst", "stayed_after_miss", "nade_unused", "no_util", "wrong_target", "peeked_with_nade", "moving_again")
LOGGED = ("every rep logs its timing: varied, jitter_s, hold_s and react_s; a varied one within its ranges "
          f"(-{EARLY} to +{LATE} s, a hold of 0 to {MAX_HOLD} s), the others the replay's own (0, 0)")
VARIED = (f"a spot with a counted win varied the bot's timing, until {STEADY_AFTER} losses in a row there "
          "(the replay's own again, until its next counted win)")


def _num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _logged(r: dict) -> bool:
    if not (isinstance(r.get("varied"), bool) and all(_num(r.get(k)) for k in ("jitter_s", "hold_s", "react_s"))):
        return False
    if not r["varied"]:  # (a swing rep holds him SWING_HOLD_S: Swing.cs)
        return r["jitter_s"] == 0 and r["hold_s"] == (SWING_HOLD_S if r.get("swing") is True else 0) and r["react_s"] > 0
    return -EARLY <= r["jitter_s"] <= LATE and 0 <= r["hold_s"] <= MAX_HOLD and r["react_s"] > 0


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The rule replayed on the rows (a spot's wins and losses go on across laps; an away rep is none)."""
    wins: dict = {}
    lost: dict = {}
    steady: dict = {}
    ok, seen = True, False
    for r in reps:
        if r.get("result") in AWAY:
            continue
        s = r.get("spot")
        want = wins.get(s, 0) > 0 and not steady.get(s, False)
        ok &= r.get("varied") is want
        seen |= want
        lost[s] = lost.get(s, 0) + 1 if r.get("result") in LOSSES else 0
        if lost[s] >= STEADY_AFTER:
            steady[s], lost[s] = True, 0
        if r.get("counted"):
            wins[s] = wins.get(s, 0) + 1
            steady[s] = False
    return [(LOGGED, bool(reps) and all(_logged(r) for r in reps)), (VARIED, seen and ok)]
