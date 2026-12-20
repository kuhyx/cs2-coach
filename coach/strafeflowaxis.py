"""Counter-strafe flow: a big, separate cue and a locked axis (review 1797522918;
plugins/StrafeFlow/StrafeFlow.Axis.cs).

The cue shared one small box at the bottom centre with the stats and the last result (about 14 %
of the frame's width), and his yaw drifted a lot, which moved the strafe axis. In cue pace the cue
is now alone in big text under the crosshair, green "D  >>>" / "<<<  A", red STOP; the stats stay
small in the center text. The axis is his yaw at Begin; turned TURN_DEG or more off it he is told
"Keep your crosshair still" (cue pace only: self pace has no cue and its judging no axis).

    every stop row: "yaw_off": his view's yaw off the axis (degrees, + left), "turns": warnings so far,
                    "cue_big": cue pace, the big text and its color as he was judged ("STOP #ff0000")
    {"t", "session", "map", "event": "turned", "yaw_off", "after": his judged stops so far, "turns", "level"}

The self-test bot turns TEST_TURN_DEG off the axis after TEST_TURN[0] stops, back after TEST_TURN[1].
"""
from __future__ import annotations

TURN_DEG = 15          # his view this far off the axis: a warning (plugin TurnDeg)
TEST_TURN = (7, 10)    # the self-test: turned for the stops after the 7th up to the 10th (TestTurnAt, TestTurnBack)
TEST_TURN_DEG = 20     # by this much (plugin TestTurnDeg)
STOP_BIG = "STOP #ff0000"  # the big cue as a cue-paced stop is judged: STOP, red


def turned(r: dict) -> bool:
    """A warning: his view turned TURN_DEG off the axis."""
    return r.get("event") == "turned"


def test_checks(rs: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's turn (the e2e gets stop rows only, so their "turns"): warned once, as it turned; its yaw off the locked axis in the rows
    judged while turned, none before or after; each cue-paced stop judged under a big red STOP."""
    stops = [r for r in rs if r.get("result") in ("clean", "slow", "let_go", "overshoot", "late", "early", "late_tap")]
    lo, hi = TEST_TURN

    def away(r: dict) -> bool:
        return lo < (r.get("stop") or 0) <= hi
    yaws = [(away(r), r.get("yaw_off")) for r in stops]
    cued = [r for r in stops if r.get("pace") != "self"]
    return [("turned 15° off the start, he was told once to keep his crosshair still",
             any(away(r) for r in stops) and all(r.get("turns") == int((r.get("stop") or 0) > lo) for r in stops)),
            ("his view was measured from the axis locked at the start",
             any(a for a, _ in yaws) and all(isinstance(y, (int, float)) and (abs(y) >= TURN_DEG) == a for a, y in yaws)),
            ("the cue showed alone in big text: STOP, red", bool(cued) and all(r.get("cue_big") == STOP_BIG for r in cued)),
            ("self pace kept no big cue",
             bool(stops) and all(r.get("cue_big") is None for r in stops if r.get("pace") == "self"))]
