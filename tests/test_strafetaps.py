"""coach.strafetaps: the taps open with tap-and-click reps, out of the gate and the weights (review 1797861631)."""
from __future__ import annotations

import unittest

from coach import strafeseed, strafetaps as T
from coach.paths import ROOT

PLUGIN = ROOT / "plugins" / "StrafeDrill"


def tap(stop: str = "counter", **kw: object) -> dict:
    return {"kind": "tap", "spot": 3, "weapon": "weapon_ak47", "result": "shot", "stop": stop, "moving": False,
            "weight": 1.0, "dmg_taken": 0, **kw}


def ad(**kw: object) -> dict:
    return {"kind": "ad", "spot": 1, "result": "won", "stop": "release", "moving": False, "weight": 1.0, **kw}


class ScoreTest(unittest.TestCase):
    def test_taps_are_counted_apart(self) -> None:
        rs = [tap(), tap("release"), tap("moving", moving=True, result="moving"), ad(), {"event": "complete"}]
        self.assertEqual(T.score(rs), {"tap_reps": 3, "tap_counter": 1})
        self.assertEqual(T.out(rs), rs[3:])

    def test_the_gate_never_sees_them(self) -> None:
        reps = [ad(t=i) for i in range(12)]
        base = strafeseed.score(reps + [{"event": "complete"}])
        with_taps = strafeseed.score([tap(t=i) for i in range(10)] + reps + [{"event": "complete"}])
        self.assertEqual(with_taps.pop("tap_counter"), 10)
        self.assertEqual(with_taps.pop("tap_reps"), 10)
        self.assertEqual(base.pop("tap_reps"), 0)
        base.pop("tap_counter")
        self.assertEqual(with_taps, base)
        self.assertEqual(with_taps["reps"], 12)
        self.assertEqual(with_taps["counter"], 0)


class ChecksTest(unittest.TestCase):
    def ok(self, reps: list[dict]) -> bool:
        [(name, ok)] = T.checks(reps)
        self.assertEqual(name, T.OPENED)
        return ok

    def test_the_opening(self) -> None:
        good = [tap(), tap("release"), tap(None), ad()]
        self.assertTrue(self.ok(good))
        self.assertFalse(self.ok(good[:2] + good[3:]))  # too few
        self.assertFalse(self.ok([ad()] + good))  # not first
        self.assertFalse(self.ok(good[:3]))  # nothing after
        self.assertFalse(self.ok([tap(), tap(spot=4), tap(), ad()]))  # two spots
        self.assertFalse(self.ok([tap(None), tap(None), tap(None), ad()]))  # no stop named
        self.assertFalse(self.ok([tap(), tap(dmg_taken=30), tap(), ad()]))  # the bot shot
        self.assertFalse(self.ok([tap(), tap(weight=3.0), tap(), ad()]))  # weight added
        self.assertIn((T.OPENED, True), strafeseed.test_checks(good))


class PluginTest(unittest.TestCase):
    def test_the_plugin_opens_with_taps(self) -> None:
        code = (PLUGIN / "StrafeDrill.Taps.cs").read_text()
        for s in (f"TapN = {T.TAP_N}, TestTapN = {T.TEST_TAP_N};", 'bot.GiveNamedItem("weapon_knife");', "Game.Freeze(bot, true);",
                  'EndRep("shot");', '"Tap, click"', "public int TapReps",
                  "var d = TapReach(pawn, o, pitch, yaw,", "- TapBackU) * flat"):
            self.assertIn(s, code)
        main = (PLUGIN / "StrafeDrill.cs").read_text()
        self.assertLess(main.index("TestOnce();"), main.index("TapStart();"))
        self.assertLess(main.index('EndRep("moving");'), main.index("if (first && TapShot())"))
        self.assertLess(main.index("TapPin(me, bot);"), main.index("if (_phase != Phase.Live) return;"))
        self.assertLess(main.index("TestStrafe(me, s, now - _repStart);"), main.index("TestTapFire(me, s, now - _repStart);"))  # the click after its tap
        self.assertIn("|| t - at < TestTapFireS || Game.Speed(me) > s.Limit) return;", code)
        self.assertIn("GoalRow(_stop == \"counter\" && moving == false && !_tapRep)", (PLUGIN / "StrafeDrill.Judge.cs").read_text())  # no COUNTER toward the target
        self.assertIn("if (!TapRecord()) _tally.Record(", (PLUGIN / "StrafeDrill.Judge.cs").read_text())
        fwd = (PLUGIN / "StrafeDrill.Forward.cs").read_text()
        self.assertIn('_tapRep ? "tap"', fwd)
        self.assertIn("_tapRep ? TapTask", fwd)
        self.assertIn("int TapReps = 0);", (PLUGIN / "Model.cs").read_text())


if __name__ == "__main__":
    unittest.main()
