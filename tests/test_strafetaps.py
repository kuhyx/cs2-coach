"""coach.strafetaps: the taps open with tap-and-click reps, out of the gate and the weights (review 1797861631)."""
from __future__ import annotations

import unittest

from coach import drillframes, strafeseed, strafetaps as T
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
        self.assertEqual(T.score(rs), {"tap_reps": 3, "tap_counter": 1, "tap_early_ms": None,
                                       "tap_back_reps": 0, "tap_back_counter": 0})
        self.assertEqual(T.score([tap(early_ms=40), tap(early_ms=90), tap(), ad(early_ms=500)])["tap_early_ms"], 65)
        self.assertEqual(T.out(rs), rs[3:])

    def test_the_gate_never_sees_them(self) -> None:
        reps = [ad(t=i) for i in range(12)]
        base = strafeseed.score(reps + [{"event": "complete"}])
        with_taps = strafeseed.score([tap(t=i) for i in range(10)] + reps + [{"event": "complete"}])
        self.assertEqual(with_taps.pop("tap_counter"), 10)
        self.assertEqual(with_taps.pop("tap_reps"), 10)
        self.assertEqual(base.pop("tap_reps"), 0)
        base.pop("tap_counter")
        self.assertIsNone(base.pop("tap_early_ms"))
        self.assertIsNone(with_taps.pop("tap_early_ms"))
        for got in (base, with_taps):
            self.assertEqual((got.pop("tap_back_reps"), got.pop("tap_back_counter")), (0, 0))
        self.assertEqual(with_taps, base)
        self.assertEqual(with_taps["reps"], 12)
        self.assertEqual(with_taps["counter"], 0)


class BriefTest(unittest.TestCase):
    def line(self, rows: list[dict]) -> str:
        return drillframes.brief({"drill": "strafe", "rows": rows})["strafe_opening"]

    def test_the_review_line(self) -> None:
        self.assertEqual(self.line([tap(), tap("moving", moving=True, early_ms=70), tap(tap_end="clean"), ad()]),
                         "tap-and-click opening: 3 reps, 2 counter-strafes, ended clean (8 of the last 10 "
                         "counter-strafed); its moving shots came a median 70 ms early")
        self.assertEqual(self.line([tap("release", tap_end="cap")]),
                         "tap-and-click opening: 1 reps, 0 counter-strafes, stopped at the 25-rep cap, never clean")
        self.assertEqual(self.line([tap()]), "tap-and-click opening: 1 reps, 1 counter-strafes")  # an old or cut session
        self.assertEqual(T.brief({"drill": "strafe", "rows": [ad()]}), {})
        self.assertEqual(T.brief({"drill": "dm", "rows": [tap()]}), {})


class ChecksTest(unittest.TestCase):
    def ok(self, reps: list[dict]) -> list[bool]:
        got = T.checks(reps)
        self.assertEqual([n for n, _ in got], [T.OPENED, T.ENDED, T.APART, T.BACK, T.OPEN, T.strafeopening.ONCE])
        return [ok for _, ok in got][:2]  # T.BACK: tests/test_strafetapback.py

    def test_the_opening(self) -> None:
        cap = [tap("release"), tap("release"), tap("release"), tap("release", tap_end="cap")]
        clean = [tap(), tap("release"), tap(tap_end="clean")]
        good = cap + clean + [ad()]
        self.assertEqual(self.ok(good), [True, True])
        self.assertFalse(self.ok([ad()])[0])  # no opening
        self.assertFalse(self.ok([ad()] + good)[0])  # not first
        self.assertFalse(self.ok(good[:-1])[0])  # nothing after
        self.assertFalse(self.ok([tap(spot=4)] + good)[0])  # two spots
        self.assertFalse(self.ok([tap(None), tap(None), ad()])[0])  # no stop named
        self.assertFalse(self.ok([tap(dmg_taken=30), ad()])[0])  # the bot shot
        self.assertFalse(self.ok([tap(), tap(weight=3.0), ad()])[0])  # weight added
        self.assertFalse(self.ok(cap + [ad()])[1])  # never clean
        self.assertFalse(self.ok(clean + [ad()])[1])  # never at the cap
        self.assertFalse(self.ok(cap + [tap(), tap(tap_end="clean"), ad()])[1])  # clean before the window was full
        self.assertFalse(self.ok(cap + [tap("release"), tap("release"), tap(tap_end="clean"), ad()])[1])  # not clean
        self.assertIn((T.ENDED, True), strafeseed.test_checks(good))


class ApartTest(unittest.TestCase):
    def ok(self, *reps: dict) -> bool:
        return dict(T.checks([*reps, ad()]))[T.APART]

    def test_never_in_his_face(self) -> None:
        def at(d: float | None, wait: float | None = None, **kw: object) -> dict:
            return tap(tap_dist=d, tap_wait_s=wait, tap_wall=wait is not None, dist=508, **kw)

        good = [at(505), at(310, 1.1), at(500, 3.0)]
        self.assertTrue(self.ok(*good))
        self.assertTrue(self.ok(*good, at(260) | {"dist": 255}))  # a nearer spot: its own distance
        self.assertFalse(self.ok(*good, at(60)))  # in his face
        self.assertFalse(self.ok(*good, at(None)))  # never measured
        self.assertFalse(self.ok(*good, at(505, dmg_taken=40)))  # stabbed
        self.assertFalse(self.ok(*good[:2]))  # no wall to the end
        self.assertFalse(self.ok(good[0], good[2]))  # none that ended
        self.assertFalse(self.ok(tap(), tap()))  # rows from before the fields

    def test_the_plugin(self) -> None:
        code = (PLUGIN / "StrafeDrill.Taps.cs").read_text()
        for s in (f"TapMinDist = {T.MIN_DIST}f;", f"TapHoldS = {T.HOLD_S:.0f}f;", "if (d < MathF.Min(TapMinDist, far)) return null;",
                  "if (TapPlace(me) is { } at) Game.Move(bot, at);", "_appearAt = now + 0.2f;", '["tap_dist"]', '["tap_wait_s"]', '["tap_wall"]'):
            self.assertIn(s, code)
        main = (PLUGIN / "StrafeDrill.cs").read_text()
        engage = main[main.index("void Engage("):main.index("HookResult OnFire(")]
        self.assertLess(engage.index("if (_tapRep) return;"), engage.index('"bot_stop 0"'))  # he never walks or stabs
        appear = (PLUGIN / "StrafeDrill.Judge.cs").read_text().split("void Appear(")[1]
        self.assertLess(appear.index("if (TapHold("), appear.index("Show(bot, s);"))
        self.assertIn("TestView(me, s, a[1])", (PLUGIN / "StrafeDrill.Bot.cs").read_text())
        self.assertTrue({"tap_dist", "tap_wait_s", "tap_wall"} <= set(strafeseed.TEST_SHOW))


class PluginTest(unittest.TestCase):
    def test_the_plugin_opens_with_taps(self) -> None:
        code = (PLUGIN / "StrafeDrill.Taps.cs").read_text()
        for s in (f"TapWindow = {T.TAP_WINDOW}, TapNeed = {T.TAP_NEED}, TapMax = {T.TAP_MAX};",
                  f"TestTapWindow = {T.TEST_WINDOW}, TestTapNeed = {T.TEST_NEED}, TestTapMax = {T.TEST_MAX};",
                  'TapReps >= window && TapCounters >= need ? "clean" : TapReps >= max ? "cap" : null;',
                  "k.TapLast == null && k.TapReps >= window", 'bot.GiveNamedItem("weapon_knife");', "Game.Freeze(bot, true);",
                  'EndRep("shot");', '"Tap, click"', "public int TapReps",
                  "var d = TapReach(pawn, o, MathF.Atan2(o.Z - Z(far), far), yaw, far);", "- TapBackU) * flat"):
            self.assertIn(s, code)
        main = (PLUGIN / "StrafeDrill.cs").read_text()
        self.assertLess(main.index("TestOnce();"), main.index("TapStart();"))
        self.assertLess(main.index('EndRep("moving");'), main.index("if (first && TapShot())"))
        self.assertLess(main.index("TapPin(me, bot);"), main.index("if (_phase != Phase.Live) return;"))
        self.assertLess(main.index("TestStrafe(me, s, now - _repStart);"), main.index("TestTapFire(me, s, now - _repStart);"))  # the click after its tap
        self.assertIn("|| t - at < TestTapFireS || Game.Speed(me) > s.Limit || TestWaitWall()) return;", code)
        self.assertIn("GoalRow(_stop == \"counter\" && moving == false && !_tapRep)", (PLUGIN / "StrafeDrill.Judge.cs").read_text())  # no COUNTER toward the target
        self.assertIn("if (!TapRecord()) _tally.Record(", (PLUGIN / "StrafeDrill.Judge.cs").read_text())
        fwd = (PLUGIN / "StrafeDrill.Forward.cs").read_text()
        self.assertIn('_tapRep ? "tap"', fwd)
        self.assertIn("_tapRep ? TapTask", fwd)
        model = (PLUGIN / "Model.cs").read_text()
        for s in ("int TapReps = 0,", "List<bool>? TapLast = null, string? TapEnd = null, bool TapRetried = false,",
                  "TapLoad(k, StrafeDrill.TapWindow);", "public bool Done(int laps) => laps > 0 && Reps >= laps * Playable;"):
            self.assertIn(s, model)
        self.assertIn("_tally.Reps < se.Laps * _tally.Playable * 3 / 4", (PLUGIN / "StrafeDrill.TestBlock.cs").read_text())
        self.assertIn("!TestNoTap ? WayKey(-_side) : 0;", (PLUGIN / "StrafeDrill.Bot.cs").read_text())
        judge = (PLUGIN / "StrafeDrill.Judge.cs").read_text()
        self.assertLess(judge.index("TestUnseenGo();"), judge.index("TestTowardGo();"))  # it overrides only when nothing else is due


if __name__ == "__main__":
    unittest.main()
