"""coach.strafecue (idea 1797862536-0): a tick when his tap has him under the limit, on while under 6 of his last 10
reps were counter-strafes; its rows' cue and cue_to_shot_ms, the score and the self-test check."""
from __future__ import annotations

import unittest
from pathlib import Path

from coach import strafecue as C
from coach import strafelate, strafeseed

ROOT = Path(__file__).resolve().parent.parent


def rep(stop: str = "counter", moving: bool | None = False, cue: bool = True, tick: float | None = None,
        tap: float | None = 90, **kw) -> dict:
    return {"result": "won", "stop": stop, "moving": moving, "cue": cue, "cue_to_shot_ms": tick, "tap_ms": tap, **kw}


class CueTest(unittest.TestCase):
    def test_on_until_six_of_the_last_ten_were_counters(self) -> None:
        rs = [rep() for _ in range(6)] + [rep("release"), rep(moving=True), {"result": "timeout_unseen", "moving": None}]
        self.assertEqual(C.on(rs), [True] * 6 + [False] * 3)  # the 7th rep: 6 counters before it
        late = [rep("release")] * 5 + [rep()] * 6 + [rep("release")] * 6
        self.assertEqual(C.on(late)[-2:], [False, True])  # the oldest counter drops out of the 10: back on
        self.assertEqual(C.on([{"result": "parked", "moving": None, "stop": None}, rep()]), [True, True])  # parked counts, no counter

    def test_tap_reps_do_not_turn_it_off(self) -> None:
        self.assertEqual(C.on([rep(kind="tap")] * 8 + [rep()]), [True] * 9)  # the plugin never records them

    def test_score(self) -> None:
        rs = [rep(tick=40), rep(tick=60), rep(cue=False), rep("release")]
        self.assertEqual(C.score(rs), {"cue_reps": 3, "cue_to_shot_ms": 50})
        self.assertEqual(C.score([rep(cue=False)]), {"cue_reps": 0, "cue_to_shot_ms": None})
        g = strafeseed.score(rs)
        self.assertEqual((g["cue_reps"], g["cue_to_shot_ms"]), (3, 50))

    def test_self_test_check(self) -> None:
        ok = [rep(tick=40), rep("release", tap=None), {"event": "spot_unseen"}]
        self.assertTrue(C.checks(ok)[0][1])
        self.assertFalse(C.checks([rep(), rep("release", tap=None)])[0][1])  # no tick timed
        self.assertFalse(C.checks([rep(tick=100, tap=90)])[0][1])  # a tick before its tap
        self.assertFalse(C.checks([rep(tick=40, tap=None)])[0][1])
        self.assertFalse(C.checks([rep(tick=40, cue=False)])[0][1])  # timed with the tick off
        self.assertFalse(C.checks([rep(tick=40)] * 7)[0][1])  # still on after 6 counters
        self.assertIn(C.checks([])[0][0], dict(strafeseed.test_checks(ok)))

    def test_the_plugin_has_it(self) -> None:
        cue = (ROOT / "plugins/StrafeDrill/StrafeDrill.Cue.cs").read_text()
        judge = (ROOT / "plugins/StrafeDrill/StrafeDrill.Judge.cs").read_text()
        model = (ROOT / "plugins/StrafeDrill/Model.cs").read_text()
        self.assertIn(f"CueReps = {C.REPS}, CueOff = {C.OFF};", cue)
        self.assertIn('["cue"] = _cueOn == true, ["cue_to_shot_ms"] = _cueToShotMs', cue)
        self.assertIn("now - t > CounterS", cue)
        self.assertIn(f"CounterS = {strafelate.COUNTER_MS / 1000}f", judge)
        for call in ("ResetCue();", "Cue(me, v, limit, now);", "CueShot(now);", ".Concat(CueRow())"):
            self.assertIn(call, judge)
        self.assertIn("Cues(o.Counter);", model)
        self.assertIn("_last = k.Last ?? new();", model)  # kept over a hot reload


if __name__ == "__main__":
    unittest.main()
