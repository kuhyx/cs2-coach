"""A placement rep also on a sideways bias (idea 1797771641-3): coach.xhairplace's side rule."""
from __future__ import annotations

import unittest

from coach import xhairplace as xp
from coach import xhairreplay as xr


def rep(side: float | None = None, deg: float | None = None, h: float | None = None, **more: object) -> dict:
    return {"result": "lost", "side_off": side, "off_deg": deg, "height_off": h, "tol_lo": -15.0, "tol_hi": 15.0} | more


class SideTest(unittest.TestCase):
    def test_leans(self) -> None:
        self.assertTrue(xp.leans([-3.1, -6.8, -6.0, -6.2]))
        self.assertTrue(xp.leans([4.0] * 4))
        self.assertFalse(xp.leans([-6.0] * 3))                  # fewer than 4
        self.assertFalse(xp.leans([-6.0] * 3 + [-3.0]))         # exactly 3: not over
        self.assertFalse(xp.leans([-6.0] * 3 + [5.0]))          # one the other way

    def test_wide(self) -> None:
        self.assertEqual(xp.OFF_DEG, 6.0)
        self.assertTrue(xp.wide([12.6, 11.1, 1.0, 1.0]))
        self.assertFalse(xp.wide([6.0] * 4))                    # exactly 2 x the gate: not over
        self.assertFalse(xp.wide([20.0] * 3))

    def test_review_spot_22(self) -> None:
        # review 1797771641: its height miss under 2 x its band, its side always left
        rows = [rep(s, d, h, tol_lo=-15.7, tol_hi=15.7) for s, d, h in
                [(-3.1, 4.0, -9.0), (-6.8, 7.0, -12.0), (-6.0, 6.1, -13.0), (-6.2, 6.3, -16.0)]]
        self.assertFalse(xp.stuck([r["height_off"] for r in rows], [15.7] * 4))
        self.assertTrue(xp.state(rows)["on"])
        self.assertFalse(xp.state(rows[:3])["on"])

    def test_measures(self) -> None:
        st = xp.state([rep(-5.0, 20.0, start_visible=True)] * 4)  # in view from the start: its degrees don't count
        self.assertEqual((st["deg"], st["on"]), ([], True))
        self.assertEqual(xp.state([rep(deg=7.0, start_visible=False)] * 3 + [rep(deg=7.0)])["deg"], [7.0] * 4)
        self.assertTrue(xp.state([rep(deg=7.0)] * 4)["on"])
        self.assertEqual(len(xp.state([rep(-5.0, 1.0)] * 9)["side"]), 4)
        self.assertFalse(xp.state([rep(-5.0, 1.0, test=1)] * 4)["on"])  # test laps take no part
        # a place rep counts none; two kept ones clear them with the heights
        on = [rep(-5.0, 1.0)] * 4
        st = xp.state([*on, rep(-9.0, 9.0, -3.0, place=True)])
        self.assertEqual((st["side"], st["kept"]), ([-5.0] * 4, 1))
        self.assertEqual(xp.state([*on, *[rep(-9.0, 9.0, -3.0, place=True)] * 2]), xp.new())

    def test_old_state(self) -> None:
        st = {"on": False, "kept": 0, "h": [], "band": []}  # saved before the side rule
        for r in [rep(-5.0)] * 4:
            xp.step(st, r)
        self.assertTrue(st["on"])

    def test_replay_copies(self) -> None:
        start = {1: xp.state([rep(-5.0, 1.0)] * 3)}
        self.assertEqual(xp.replay([rep(-5.0, spot=1), rep(-5.0, spot=1)], start), [False, True])
        self.assertEqual(len(start[1]["side"]), 3)  # the start states are not changed

    def test_checks_name(self) -> None:
        self.assertIn("side errors", xp.checks([])[0][0])

    def test_constants_match_the_plugin(self) -> None:
        src = (xr.ROOT / "plugins" / "XhairReplay" / "PlaceSide.cs").read_text()
        self.assertIn(f"public const int Last = {xp.SIDE_LAST};", src)
        self.assertIn(f"public const float SideDeg = {xp.SIDE_DEG:g}f, OffDeg = {xp.OFF_DEG:g}f;", src)


if __name__ == "__main__":
    unittest.main()
