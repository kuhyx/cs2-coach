"""Strafe drill: a finish line in COUNTERs (plugins/StrafeDrill/StrafeDrill.Goal.cs).

Review 1797861631: he called the taps the worst drill; the block ran on a clock and 85 of 88 judged shots were
no COUNTER, so nothing showed that he was getting closer to done. session() now writes "counter_target":
START COUNTERs at first, STEP more each time a session reached it (target()), the same again when it did not.
A COUNTER's one sentence on the HUD says "COUNTER 3/10" in place of its ms (the ms stays on his console and in
the row's tap_ms); the other results keep theirs. The COUNTER that reaches the target ends the session
"complete", so the coach logs it and the day is done (coach.serverdrills.evidence: a complete session meets
its requirement); the minutes stay the upper limit ("timeup"), and with under 5 of them left the taps go on. Every rep row says "counter_target" and
"counters" (the session's COUNTERs, its own too: the gate's, a counter stop not moving at the shot), the end
row "goal_met" too; score() adds the three. The self-test's target (TEST_TARGET) is never reached, so its laps
end it as before; its rows must count each COUNTER and say "COUNTER n/99".
"""
from __future__ import annotations

from coach import strafeflowrows

START = 10        # the first session's target
STEP = 5          # added once a session reached it
TEST_TARGET = 99  # the self-test's: above its COUNTERs, so its laps end it
ENDS = ("complete", "timeup")
CHECK = "each COUNTER was counted toward the session's target, its sentence 'COUNTER n/99' in place of the ms"


def target(rows: list[dict] | None = None) -> int:
    """The next session's target from the plugin's past `rows` (None: its results.jsonl): the last real
    session's end row with a target, STEP more when it was met; START when there is none."""
    rs = strafeflowrows.past_rows("strafe") if rows is None else rows
    ends = [r for r in rs if r.get("event") in ENDS and isinstance(r.get("counter_target"), int) and not r.get("test")]
    if not ends:
        return START
    last = ends[-1]
    return last["counter_target"] + (STEP if last.get("goal_met") else 0)


def counted(r: dict) -> bool:
    """A rep the target counts: a counter stop, not moving at the shot (StrafeDrill Outcome.Counter)."""
    return r.get("stop") == "counter" and r.get("moving") is False


def score(rs: list[dict], reps: list[dict]) -> dict:
    """"counter_target", "counters" and "goal_met": the end row's, else from the last rep row (None: no target)."""
    end = next((r for r in reversed(rs) if r.get("event") in ENDS), {})
    last = next((r for r in reversed(reps) if "counter_target" in r), {})
    t = end.get("counter_target", last.get("counter_target"))
    n = end.get("counters", last.get("counters"))
    line = last.get("fasts", n)  # the FASTs, with a click level (coach.strafelevel)
    met = end.get("goal_met", t is not None and line is not None and line >= t)
    return {"counter_target": t, "counters": n, "goal_met": met if t is not None else None}


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's: every rep row carries TEST_TARGET and the COUNTERs so far, each COUNTER's sentence the count."""
    n, ok = 0, bool(reps)  # its bot rarely counter-strafes: a run may have none
    for r in reps:
        n += counted(r)
        ok = ok and r.get("counter_target") == TEST_TARGET and r.get("counters") == n
        if counted(r) and r.get("result") not in ("unfinished", "sprayed"):  # FINISH <hp> (coach.strafefollow), SPRAYED (coach.strafespray) outrank it
            ok = ok and r.get("hud_result") == f"COUNTER {r.get('fasts', n)}/{TEST_TARGET}"
    return [(CHECK, ok)]
