"""Counter-strafe flow at his own pace (review 1797522918; plugins/StrafeFlow/StrafeFlow.Self.cs).

His words were "flow of counter strafe ... how long I can keep it up", and his 27 peak-0 stops look
like his own A-D rhythm run against the cue timer. session.json's "pace": "self" (PACE, the default)
has no cues: each time he runs A or D and taps the other key, that stop is judged from the tap.
Clean: under the limit within 0.15 s of the tap and still under 0.1 s later; a run that peaked under
SYNC_PEAK x the gun's run speed is not judged (the row's "short": such runs so far); only letting go is
"let_go"; a tap after he had already slowed under that speed is "late_tap" (plugin LateTap; clean
false, streak 0, but a stop from speed: _cueSpeed is the run's peak, so it counts toward the
session's synced stops; review 1797611987). The HUD is his streak alone, big. "pace": "cue" keeps the
cued drill (levels and all) for reaction work. Each stop row says its "pace"; a self row's react_ms
and level_best are null, its gap_ms is the gap to the tap (coach.strafeflowgap) and its sound its
result's (coach.strafeflowding). Self rows are stops as any (clean_pct, streak) but have no level:
standing() skips them and score() keeps their best streak as "self".

Review 1797772732 (builds on idea 1797611987-0; plugin StrafeFlow.Peak.cs): a stop needs a run that
peaked at SYNC_PEAK x the gun's run speed (183 u/s for the AK), so a run peaking at 172-182 u/s is a
short run too, not judged and not counted; and a tap under AT_SPEED x top whose counter key went down
within ROLL_MS of the run key going up, or before it, is a tap (clean or slow), not late_tap: his
stop 1 had a gap of 0 ms but was LATE TAP because its run peaked at exactly 172 u/s.
"""
from __future__ import annotations

from coach.strafeflowding import test_checks as ding_checks

PACE = "self"        # the session's pace: "self" (his own) or "cue"
TEST_SELF = 10       # the self-test: this many self-paced stops after its cue ones
SELF_STOP_MS = 150   # clean: under the limit this soon after his tap (plugin SelfStopS)
AT_SPEED = 0.8       # under this share of the gun's run speed at the tap: he had slowed (plugin AtSpeed)
SYNC_PEAK = 0.85     # a stop needs a run that peaked at this share of it (plugin SyncPeak)
ROLL_MS = 32         # a tap this soon after the run key went up, or before: a roll, not late_tap (plugin GapGreenMs):
#                      2 ticks of 15.625 ms (31 ms) pass; at 30 only 1 tick did (review 1797861550)


def self_paced(r: dict) -> bool:
    """A stop at his own pace (no cue)."""
    return r.get("pace") == "self"


def rolled(gap_ms: int | None) -> bool:
    """His counter key went down within ROLL_MS of the run key's release, or before it (plugin Rolled)."""
    return isinstance(gap_ms, int) and gap_ms <= ROLL_MS


def test_checks(rs: list[dict], top: float) -> list[tuple[str, bool]]:
    """The self-test's self-paced stops: its bot runs at speed and taps (clean), every third run
    lets go (let_go), its second run is short (not judged); clean ones in a row make a streak."""
    own = [r for r in rs if "result" in r and self_paced(r)]
    streaks = [r.get("streak", 0) for r in own]
    counted = all(b == (a + 1 if r.get("clean") else 0) for a, b, r in zip(streaks, streaks[1:], own[1:]))
    return [("self pace: his own stops were judged, no cue", len(own) == TEST_SELF
             and all(r.get("level_best") is None and "gap_ms" in r for r in own)), *ding_checks(own),
            ("self pace: a dead stop after a run at speed was clean, timed from the tap",
             any(r["result"] == "clean" and (r.get("cue_speed") or 0) >= AT_SPEED * top
                 and (r.get("stop_ms") or 999) <= SELF_STOP_MS for r in own)),
            ("self pace: letting go was not clean (let_go)",
             any(r["result"] == "let_go" and r.get("clean") is False for r in own)),
            ("self pace: a tap after he had slowed was late_tap, not clean, still a stop from speed",
             any(r["result"] == "late_tap" and r.get("clean") is False and r.get("streak") == 0
                 and r.get("in_sync") is True and (r.get("cue_speed") or 0) >= AT_SPEED * top
                 and not rolled(r.get("gap_ms")) for r in own)),
            ("self pace: a short run was not judged", bool(own) and own[-1].get("short") == 1
             and all((r.get("peak") or 0) >= SYNC_PEAK * top for r in own)),
            ("self pace: a run stopped dead with no counter key was blocked, not judged",
             bool(own) and own[-1].get("blocked") == 1),
            ("self pace: clean stops in a row made the streak", counted and max(streaks, default=0) >= 2)]
