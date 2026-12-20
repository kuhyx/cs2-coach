"""A stop-check rep after a run of moving first shots (plugins/PeekReplay/PeekReplay.StopCheck.cs), [1797601701-2].

Review 1797601701: 8 moving first shots in 14 reps (rows 217 to 230), after losses in a row; his note: "I was rushing
and not thinking about stopping". Builds on idea 1797596495-2 (a lost spot comes again) and idea 1797597201-0 (a
moving win doesn't clear, "won_moving"). After NEED of a spot's last WINDOW reps (AFK ones aside) had a moving first
shot, its next rep is a stop check: the killer is held at his path's start until he has stood still (under
STILL_SPEED u/s) STILL_S in a row (or MAX_S); the HUD's instruction line says "STOP CHECK: stand still, then
peek" in place of the footer. A moving first shot in that rep, won or lost, is MOVING_AGAIN: a loss, never a win. A
still one clears the spot's window; a moving one keeps it. Not on a nade spot (its Prep waits there). Every row logs
"stop_check" and "stop_check_s" (the hold, null off a check rep). The self-test's window is 1 moving shot (TEST_NEED):
the first check is pushed (moving_again), the next held still.
"""
from __future__ import annotations

MOVING_AGAIN = "moving_again"
NEED, TEST_NEED, WINDOW = 2, 1, 4  # StopCheck.cs: moving first shots in a spot's last WINDOW reps (the plugin's trigger)
STILL_S, STILL_SPEED, MAX_S = 0.4, 5.0, 10.0  # CheckStillS, CheckSpeed, CheckMaxS
LOGGED = "every rep logs stop_check, and stop_check_s (the hold, 0 to 10 s) on a check rep, else null"
RULE = (f"a {MOVING_AGAIN} rep was a check rep with a moving first shot, a loss never counted; no check rep's "
        "first shot was a win on the move")
STAGED = f"a staged check rep ended {MOVING_AGAIN}, and a later check rep went on with its first shot still"


def _num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _row(r: dict) -> bool:
    if not isinstance(r.get("stop_check"), bool) or "stop_check_s" not in r:
        return False
    s = r["stop_check_s"]
    return (_num(s) and 0 <= s <= MAX_S + 0.1) if r["stop_check"] else s is None


def _ruled(r: dict) -> bool:
    if r.get("result") == MOVING_AGAIN:
        return r.get("stop_check") is True and r.get("moving") is True and r.get("won") is False and r.get("counted") is False
    return not (r.get("stop_check") is True and r.get("moving") is True and r.get("won") is True)


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    again = next((i for i, r in enumerate(reps) if r.get("result") == MOVING_AGAIN), None)
    return [(LOGGED, bool(reps) and all(_row(r) for r in reps)),
            (RULE, bool(reps) and all(_ruled(r) for r in reps)),
            (STAGED, again is not None and any(r.get("stop_check") is True and r.get("moving") is False
                                              and r.get("result") != MOVING_AGAIN for r in reps[again + 1:]))]
