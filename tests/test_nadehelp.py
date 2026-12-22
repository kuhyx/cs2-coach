"""coach.nadehelp: NadeDrill Help.cs's help by the size of the miss, and its self-test checks."""
from __future__ import annotations

import unittest

from coach import nadehelp


class Level(unittest.TestCase):
    def test_level(self) -> None:
        lv = nadehelp.level
        self.assertEqual(lv(None, None, 100.0, 90.0), "hints")   # stuck: no throw
        self.assertEqual(lv(3.7, 0.0, 200.0, 90.0), "fade")   # near, inside 3 rings
        self.assertEqual(lv(3.7, 0.0, 280.0, 90.0), "hints")   # near, the burst past 3 rings
        self.assertEqual(lv(3.7, 0.0, None, 90.0), "hints")   # no burst
        self.assertEqual(lv(0.0, 6.0, 100.0, 90.0), "hints")   # 6°: not under it
        self.assertEqual(lv(0.0, 12.0, 100.0, 90.0), "hints")   # 12°: not over it
        self.assertEqual(lv(0.0, 20.0, 100.0, 90.0), "learn")   # the self-test's 20° off
        self.assertEqual(lv(-15.1, 3.2, 405.0, 250.0), "learn")   # review 1797711069's spot 4, its closest
        self.assertEqual(lv(44.3, 9.8, 2000.0, 90.0), "learn")   # review 1797596074's spot 2
        self.assertEqual(lv(8.6, 8.6, 500.0, 90.0), "learn")   # 12.2° together

    def test_stage(self) -> None:
        first = {"label": "A", "land": [1.0, 2.0, 3.0], "radius": 120.0}
        self.assertEqual(nadehelp.stage(first), {"label": "A" + nadehelp.NEAR, "land": [241.0, 2.0, 3.0], "radius": 120.0})
        self.assertEqual(nadehelp.stage({"label": "B", "land": [0.0, 0.0, 0.0]})["land"], [180.0, 0.0, 0.0])


class Checks(unittest.TestCase):
    def test_checks(self) -> None:
        near = {"spot": 7, "label": "A" + nadehelp.NEAR, "first": True, "shown": False, "suspect": False, "landed": False,
                "dpitch": 0.0, "dyaw": 0.0, "dist": 170.0, "help_level": "fade"}
        nudge = {"spot": 7, "label": near["label"], "first": False, "landed": False, "view": "nudge", "level": "fade",
                 "pictured": None}
        stuck = {"spot": 2, "label": "B", "first": True, "shown": False, "landed": False, "dpitch": None, "dyaw": None,
                 "help_level": "hints"}
        marks = {"spot": 2, "label": "B", "first": False, "landed": True, "view": "hints"}
        far = {**stuck, "dpitch": 44.3, "dyaw": 9.8, "dist": 900.0, "help_level": "learn"}
        exact = {**marks, "view": "learn", "shown": True}

        def ok(rows: list[dict]) -> list[bool]:
            return [x for _, x in nadehelp.checks(rows)][:3:2]
        self.assertEqual(ok([stuck, marks, near, nudge]), [True, True])
        self.assertEqual(ok([far, exact, near, nudge]), [True, True])
        self.assertEqual(ok([]), [False, False])
        self.assertEqual(ok([stuck, marks]), [True, False])   # no near miss
        self.assertEqual(ok([far, marks, near, nudge]), [False, True])   # a big miss, then only the marks
        self.assertEqual(ok([{**far, "help_level": "hints"}, marks, near, nudge]), [False, True])   # not its error's
        self.assertEqual(ok([{**near, "dpitch": 7.0}, nudge]), [False, True])   # fade over 6°
        self.assertEqual(ok([{**near, "dist": None}, nudge]), [False, True])   # fade with no burst
        self.assertEqual(ok([stuck, {**marks, "spot": 3}, near, nudge]), [False, True])   # another spot next
        self.assertEqual(ok([{**stuck, "first": False, "landed": True}, marks, near, nudge]), [False, True])   # not counted
        self.assertEqual(ok([stuck, {**marks, "help_level": "hints"}, near, nudge]), [False, True])   # on a landed row
        self.assertEqual(ok([stuck, marks, near, {**nudge, "pictured": 0.0}]), [True, False])   # pictured
        self.assertEqual(ok([stuck, marks, near, {**nudge, "level": "hints"}]), [True, False])
        self.assertEqual(ok([stuck, marks, {**near, "help_level": "hints"}, {**nudge, "view": "hints"}]), [True, False])

    def test_later(self) -> None:
        """Review 1797711069: spot 4's later misses, 24° then 15° off on the marks."""
        miss = {"spot": 4, "label": "Car", "first": False, "shown": False, "retest": False, "suspect": False, "landed": False,
                "dpitch": -23.7, "dyaw": -4.5, "help_level": "learn", "view": "hints"}
        exact = {**miss, "landed": True, "shown": True, "view": "learn", "help_level": None, "dpitch": 0.1, "dyaw": 0.0}
        small = {**miss, "dpitch": -8.0, "dyaw": 3.0, "help_level": None}
        stuck = {"spot": 1, "label": "B", "first": True, "shown": False, "landed": False, "dpitch": None, "dyaw": None,
                 "help_level": "hints"}
        marks = {"spot": 1, "label": "B", "first": False, "landed": True, "view": "hints"}

        def ok(rows: list[dict]) -> list[bool]:
            return [x for _, x in nadehelp.checks(rows)][:2]
        self.assertEqual(ok([stuck, marks, miss, exact, small, miss]), [True, True])
        self.assertEqual(ok([stuck, marks, small, marks]), [True, False])   # no big later miss
        self.assertEqual(ok([stuck, marks, miss, {**exact, "shown": False}]), [True, False])   # not on the exact angles
        self.assertEqual(ok([stuck, marks, miss, {**exact, "view": "hints"}]), [True, False])
        self.assertEqual(ok([stuck, marks, {**miss, "help_level": None}, exact]), [True, False])   # big, no help logged
        self.assertEqual(ok([stuck, marks, miss, exact, {**small, "help_level": "learn"}, exact]), [True, False])   # small, help
        self.assertEqual(ok([stuck, marks, miss, exact, {**small, "help_level": "fade"}]), [True, False])   # a later fade
        self.assertEqual(ok([stuck, marks, miss, {**exact, "label": "next"}, miss]), [True, False])   # last row: none after
        self.assertEqual(ok([stuck, marks, {**miss, "retest": True, "help_level": None}, exact]), [True, False])   # a retest: not a later miss
        self.assertEqual(ok([stuck, marks, {**miss, "retest": True}, exact]), [False, False])   # ... and no help on it
        self.assertTrue(nadehelp.big(miss) and not nadehelp.big(small) and not nadehelp.big({"dpitch": None, "dyaw": 1.0}))

if __name__ == "__main__":
    unittest.main()
