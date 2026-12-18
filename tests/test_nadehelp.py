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
        self.assertEqual(lv(0.0, 20.0, 100.0, 90.0), "hints")   # the self-test's 20° off: not over it
        self.assertEqual(lv(44.3, 9.8, 2000.0, 90.0), "learn")   # review 1797596074's spot 2
        self.assertEqual(lv(14.2, 14.2, 500.0, 90.0), "learn")   # 20.1° together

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
            return [x for _, x in nadehelp.checks(rows)]
        self.assertEqual(ok([stuck, marks, near, nudge]), [True, True])
        self.assertEqual(ok([far, exact, near, nudge]), [True, True])
        self.assertEqual(ok([]), [False, False])
        self.assertEqual(ok([stuck, marks]), [True, False])   # no near miss
        self.assertEqual(ok([far, marks, near, nudge]), [False, True])   # a big miss, then only the marks
        self.assertEqual(ok([{**far, "help_level": "hints"}, marks, near, nudge]), [False, True])   # not its error's
        self.assertEqual(ok([{**near, "dpitch": 7.0}, nudge]), [False, True])   # fade over 6°
        self.assertEqual(ok([{**near, "dist": None}, nudge]), [False, True])   # fade with no burst
        self.assertEqual(ok([stuck, {**marks, "spot": 3}, near, nudge]), [False, True])   # another spot next
        self.assertEqual(ok([{**stuck, "first": False}, marks, near, nudge]), [False, True])   # not counted
        self.assertEqual(ok([stuck, {**marks, "help_level": "hints"}, near, nudge]), [False, True])   # on a landed row
        self.assertEqual(ok([stuck, marks, near, {**nudge, "pictured": 0.0}]), [True, False])   # pictured
        self.assertEqual(ok([stuck, marks, near, {**nudge, "level": "hints"}]), [True, False])
        self.assertEqual(ok([stuck, marks, {**near, "help_level": "hints"}, {**nudge, "view": "hints"}]), [True, False])


if __name__ == "__main__":
    unittest.main()
