"""Counter-strafe flow: STOP only after he has reached speed (review 1797522918; plugins/StrafeFlow/
StrafeFlow.Miss.cs).

A run of 0.5 s from the cue was too short: his ~250 ms reaction plus ~300 ms to accelerate left him
at 120-160 u/s at STOP, just under 0.8 x the gun's run speed, so 42 of his 110 stops were "no_move".
Now the run's hold (normal 0.2-0.8 s, fast and chain 0.3-0.8 s) starts when he first reaches 0.8 x
the run speed. Not at speed MISS_S after the cue, the same cue comes again, and one row

    {"t", "session", "map", "result": "no_move", "dir", "peak", "missed": his misses so far,
     "after": his judged stops so far, "level", "name", "clean": false}

is written for it, not one per cue again. A miss is no stop: not in his stops, clean_pct or streak
(a row from before, judged as a stop, is a miss too); score() reports them apart as "cue_missed".
At speed and slower again by STOP (he let go before it) is a judged stop, "early", not clean.
The self-test bot ignores the session's first cue: it is missed once, then run.
"""
from __future__ import annotations

MISS_S = 2.0  # not at speed this long after the cue: the cue again (plugin MissS)


def missed(r: dict) -> bool:
    """A cue he never reached speed on (no stop)."""
    return r.get("result") == "no_move"


def test_checks(rs: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's first cue, ignored by the bot: one no_move row, then the same cue again and
    a judged stop that way; no stop was judged on a cue under speed."""
    misses = [i for i, r in enumerate(rs) if missed(r)]
    first = misses[0] if misses else None
    after = next((r for r in rs[first + 1:] if not missed(r)), None) if first is not None else None
    return [("a cue he never ran on was missed once, no stop judged (no_move)",
             first is not None and rs[first].get("after") == 0 and rs[first].get("missed") == 1),
            ("then the same cue came again and was run", after is not None and after.get("dir") == rs[first].get("dir")),
            ("STOP came only once he was at speed (no early stop)",
             any(not missed(r) for r in rs) and all(r.get("result") != "early" for r in rs))]
