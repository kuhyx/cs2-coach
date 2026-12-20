"""The xhair drill's placement rep (idea 1797606364-2): coach.xhairplace."""
from __future__ import annotations

import re
import unittest

from coach import xhairplace as xp
from coach import xhairreplay as xr

CHECK = xp.checks([])[0][0]


def row(h: float | None, band: float | None = 15.0, place: bool = False, test: int = 0, kept: bool = True,
        **more: object) -> dict:
    r: dict = {"result": "lost", "height_off": h, "place": place}
    if band is not None:
        r |= {"tol_lo": -band, "tol_hi": band}
    if not kept:
        r["result"] = "height"
    return r | ({"test": test} if test else {}) | more


class RuleTest(unittest.TestCase):
    def test_stuck(self) -> None:
        self.assertTrue(xp.stuck([-60] * 5, [15] * 5))
        self.assertTrue(xp.stuck([40] * 5, [15] * 5))
        self.assertFalse(xp.stuck([-60] * 4, [15] * 4))                  # fewer than 5
        self.assertFalse(xp.stuck([-60] * 4 + [20], [15] * 5))           # one the other way
        self.assertFalse(xp.stuck([-30] * 5, [15] * 5))                  # exactly 2 x the band: not over
        self.assertFalse(xp.stuck([-60] * 4 + [0], [15] * 5))            # 0 is on neither side
        self.assertTrue(xp.stuck([-31] * 5, [15] * 5))

    def test_band_side(self) -> None:
        self.assertEqual(xp.band_side(row(-50, 30) | {"tol_lo": -54.0}), 54.0)  # a sniper's lower side
        self.assertEqual(xp.band_side(row(50, 30)), 30.0)
        self.assertEqual(xp.band_side(row(-50, None)), xp.HEIGHT_TOL)           # an old row: the flat band

    def test_state_turns_on_and_ends_after_two_kept(self) -> None:
        st = xp.state([row(-90) for _ in range(5)])
        self.assertEqual((st["on"], st["kept"], len(st["h"])), (True, 0, 5))
        # a place rep that missed the height resets the count; a kept one counts; two end the mode
        rows = [row(-90) for _ in range(5)] + [row(-3, place=True, kept=False), row(-3, place=True), row(2, place=True)]
        self.assertEqual(xp.state(rows[:6])["kept"], 0)
        self.assertEqual(xp.state(rows[:7])["kept"], 1)
        self.assertEqual(xp.state(rows), xp.new())  # off, the heights start over
        # a place rep not judged (height_off null) is no kept rep
        self.assertEqual(xp.state([*rows[:5], row(None, place=True)])["kept"], 0)
        # 5 fresh misses bring it back; test laps and unjudged reps take no part
        again = [*rows, *[row(-90) for _ in range(4)], row(-90, test=1), row(None), row(-90)]
        self.assertTrue(xp.state(again)["on"])
        self.assertFalse(xp.state(again[:-1])["on"])
        self.assertEqual(len(xp.state([row(-90) for _ in range(9)])["h"]), 5)

    def test_replay(self) -> None:
        start = {1: xp.state([row(-90) for _ in range(5)])}
        reps = [row(-5, spot=1, place=True), row(-5, spot=1, place=True, test=1), row(-5, spot=1, place=True),
                row(-90, spot=1), row(-90, spot=2)]
        # place reps: the first; the test lap's rep never; the third (kept 1 then 2); then off
        self.assertEqual(xp.replay([r | {"place": None} for r in reps], start), [True, False, True, False, False])
        self.assertEqual(start[1]["kept"], 0)  # the start states are not changed
        # a spot turns stuck during the session: 5 misses, then place
        misses = [row(-90, spot=2) for _ in range(6)]
        self.assertEqual(xp.replay(misses, {}), [False] * 5 + [True])

    def test_stage_rows(self) -> None:
        self.assertEqual(xp.stage_rows(None), [])
        rows = xp.stage_rows({"label": "a (turned)", "match_deg": 4.0})
        self.assertEqual(len(rows), 6 + 5)
        self.assertTrue(xp.state(rows)["on"])
        out = xr.weigh([{"label": "a (turned)", "match_deg": 4.0}, {"label": "a", "match_deg": 4.0}], rows, "d")
        self.assertEqual([s["place"]["on"] for s in out], [True, False])

    def test_checks(self) -> None:
        def r(i: int, place: bool, h: float = -5.0, **kw: object) -> dict:
            return row(h, spot=i, place=place, place_s=0.4 if place else None, **kw)
        ok = [r(1, True), r(2, False), r(1, False, test=1), {"event": "complete"}]
        self.assertTrue(dict(xr.test_checks(ok))[CHECK])
        for bad in ([], [r(1, False)],                                                          # none placed
                    [r(1, True), r(1, True, test=1)],                                          # placed in a test lap
                    [r(1, True), {k: v for k, v in r(2, False).items() if k != "place_s"}],    # place_s missing
                    [r(1, True) | {"place_s": None}],                                          # place_s on a place rep missing
                    [r(1, True), r(2, False) | {"place_s": 0.5}]):                             # place_s on a normal rep
            self.assertFalse(xp.place_ok(bad, xp.STAGED), bad)

    def test_constants_match_the_plugin(self) -> None:
        src = (xr.ROOT / "plugins" / "XhairReplay" / "Place.cs").read_text()
        self.assertIn(f"public const int Last = {xp.PLACE_LAST}, Keep = {xp.PLACE_KEEP};", src)
        self.assertIn(f"public const float Times = {xp.PLACE_TIMES:g}f, HoldS = 0.5f", src)
        self.assertTrue(re.search(r"mean[^\n]*Times", src) or "Times x" in src)


if __name__ == "__main__":
    unittest.main()
