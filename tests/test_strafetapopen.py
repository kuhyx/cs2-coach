"""coach.strafetaps: the tap-and-click spot has open space in front (idea 1798650748-1, StrafeDrill.TapOpen.cs)."""
from __future__ import annotations

import unittest

from coach import strafeseed, strafetaps as T
from coach.paths import ROOT

PLUGIN = ROOT / "plugins" / "StrafeDrill"
LANE, MID, FAR = [15, 555, 211, 509, 180], [12, 448, 448, 448, 402], [16, 605, 565, 605, 400]  # [spot, dist, left, start, right]


def tap(spot: int = 16, reach: list[int] | None = None, seen: list[list[int]] | None = None, **kw: object) -> dict:
    return {"kind": "tap", "spot": spot, "weapon": "weapon_ak47", "result": "shot", "stop": "counter", "moving": False,
            "tap_reach": reach or FAR[2:], "test_reaches": [LANE, MID, FAR] if seen is None else seen, **kw}


class OpenTest(unittest.TestCase):
    def ok(self, *reps: dict) -> bool:
        return dict(T.checks([*reps, {"kind": "ad"}]))[T.OPEN]

    def test_the_open_spot_nearest_mid_range(self) -> None:
        later = {"kind": "tap", "spot": 16}
        self.assertTrue(self.ok(tap(), later))
        self.assertFalse(self.ok(tap(15, LANE[2:])))  # nearest by its distance alone: the lane
        self.assertFalse(self.ok(tap(12, MID[2:])))  # open too, but further from mid-range
        self.assertFalse(self.ok(tap(reach=[565, 605, 399])))  # another spot's reaches
        self.assertFalse(self.ok(later, tap()))  # not on the first tap row
        self.assertFalse(self.ok(tap(), tap(15, LANE[2:], tap_back=1)))  # a hot reload chose another way
        self.assertFalse(self.ok())  # no tap rep

    def test_none_open(self) -> None:
        tight = [[3, 871, 312, 860, 250], [4, 590, 260, 300, 240], [5, 700, 700, 700, 250]]
        self.assertTrue(self.ok(tap(5, tight[2][2:], tight)))  # the longest shortest reach, the nearer to mid-range of two
        self.assertFalse(self.ok(tap(4, tight[1][2:], tight)))
        self.assertFalse(self.ok(tap(3, tight[0][2:], tight)))

    def test_old_rows(self) -> None:
        old = {"kind": "tap", "spot": 15, "weapon": "weapon_p250", "result": "shot", "stop": "counter", "moving": False}
        self.assertFalse(self.ok(old))  # only the self-test asks for them
        new = old | {"tap_reach": [500, 555, 420]}  # his own sessions: no "test_reaches"
        self.assertEqual(T.score([old]), T.score([new]))
        self.assertEqual(strafeseed.score([old]), strafeseed.score([new]))
        self.assertEqual(T.brief({"drill": "strafe", "rows": [old]}), T.brief({"drill": "strafe", "rows": [new]}))


class PluginTest(unittest.TestCase):
    def test_the_plugin(self) -> None:
        code = (PLUGIN / "StrafeDrill.TapOpen.cs").read_text()
        for s in (f"TapOpenU = {T.OPEN_U}f;", "TapSideU = 64f;", "if (ReferenceEquals(_openOf, spots)) return _openSpot;",
                  "Seed: null, Peek: null, ClosePistol: false", "reach[i].Min() >= TapOpenU", '["tap_reach"]', "new[] { i + 1, spots[i].Dist }"):
            self.assertIn(s, code)
        taps = (PLUGIN / "StrafeDrill.Taps.cs").read_text()
        for s in (f"TapMidDist = {T.MID_DIST}f;", "TapSpot(se.Spots) is not (>= 0 and var i)", "TapStood() => new(TapOpenRow())"):
            self.assertIn(s, taps)
        self.assertTrue({"tap_reach", "test_reaches"} <= set(strafeseed.TEST_SHOW))


if __name__ == "__main__":
    unittest.main()
