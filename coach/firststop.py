"""The first shot's counter-strafe rule, checked in every drill that links plugins/PeekReplay/FirstStop.cs, [1797867216-0].

Review 1797867216: his key log had 9 counter-strafed first shots in 17, the plugin's rows 1. FirstStop called a stop
"counter" only with the other key tapped within CounterS (150 ms) before the SHOT, so tap, stop, aim 0.15 s or more,
shoot was "release" (or "still" after 0.3 s), and swing spots, which count only a counter, refused such wins. Now the
tap must belong to the last stop: at most CounterS before his last tick over the gun's limit, however long he aims
after it, checked before "still". Moving again without a tap is still a release (the last fast tick moves on).
FirstStop replays the rule on made-up ticks (tap, stop, shot 0.4 s later = counter; no tap = still; moving again
untapped = release) and logs the result on every row with a stop as "stop_rule_ok"; checks() is the e2e's, run by
the peeks self-test (coach.peekburst.selftest) and the trade one (coach.tradestop.checks).
"""
from __future__ import annotations

FIELD = "stop_rule_ok"
RULE = ("FirstStop's rule held on its own ticks: a tap, a stop and a shot 0.4 s later was counter, no tap still, "
        "moving again untapped release (stop_rule_ok on every row with a first shot)")


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The e2e's: every rep with a first shot logged stop_rule_ok true, and one did."""
    shot = [r for r in reps if r.get("stop") is not None]
    return [(RULE, bool(shot) and all(r.get(FIELD) is True for r in shot))]
