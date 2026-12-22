"""coach.nadeedgehelp: NadeDrill EdgeHelp.cs's help after an edge landing far off, and its self-test checks."""
from __future__ import annotations

import unittest

from coach import nadeedgehelp as E, nadehelp, nadeselfflash


class Of(unittest.TestCase):
    def test_of(self) -> None:
        self.assertIsNone(E.of(None, 1.0, "blind"))   # no aim
        self.assertIsNone(E.of(2.6, 0.0, "blind"))   # review 1797771266's 2.6°: small
        self.assertEqual(E.of(9.7, 0.0, "blind"), "fade")   # its 9.7°
        self.assertEqual(E.of(0.0, 6.0, "test"), "fade")   # 6°: from it
        self.assertIsNone(E.of(9.7, 0.0, "hints"))   # the marks stay
        self.assertIsNone(E.of(9.7, 0.0, "fade"))
        self.assertEqual(E.of(0.0, 12.0, "hints"), "learn")   # 12°: from it, at any level
        self.assertEqual(E.of(8.6, 8.6, "blind"), "learn")   # 12.2° together
        self.assertEqual(E.err({"dpitch": 3.0, "dyaw": 4.0}), 5.0)

    def test_edge(self) -> None:
        r = {"landed": True, "grade": "edge", "shown": False, "suspect": False, "retest": False}
        self.assertTrue(E.edge(r))
        for k, v in (("landed", False), ("grade", "centred"), ("shown", True), ("suspect", True), ("retest", True)):
            self.assertFalse(E.edge({**r, k: v}), k)

    def test_stage(self) -> None:
        car = {"label": "CT A Car Bottom Flash", "nade": "flashbang", "ang": [-10.0, 90.0], "stage": "learn"}
        smoke = {"label": "Car Bottom Flash smoke", "nade": "smokegrenade", "ang": [0.0, 0.0]}
        self.assertEqual(E.stage([smoke, car]), [{**car, "label": car["label"] + E.TEST, "stage": "aim",
                                                  "ang": [nadeselfflash.PITCH, 90.0]}])
        self.assertEqual(E.stage([smoke]), [])


class Checks(unittest.TestCase):
    first = {"spot": 9, "label": "Car" + E.TEST, "first": True, "shown": False, "suspect": False, "retest": False,
             "landed": True, "grade": "edge", "level": "blind", "dpitch": 0.0, "dyaw": 8.0, "help_level": "fade"}
    nudge = {**first, "first": False, "level": "fade", "view": "nudge", "dyaw": 0.0, "help_level": None}
    far = {**first, "label": "B", "first": False, "level": "hints", "dpitch": 13.0, "dyaw": 0.0, "help_level": "learn"}
    exact = {**far, "shown": True, "level": "learn", "view": "learn", "help_level": None}

    def ok(self, rows: list[dict]) -> list[bool]:
        return [x for _, x in E.checks(rows)]

    def test_checks(self) -> None:
        f, n, b, x = self.first, self.nudge, self.far, self.exact
        self.assertEqual(self.ok([f, n, b, x]), [True, True])
        self.assertEqual(self.ok([]), [False, False])
        self.assertEqual(self.ok([b, x]), [False, False])   # no staged one
        self.assertEqual(self.ok([{**f, "help_level": None}, n]), [False, False])   # no help logged
        self.assertEqual(self.ok([f, {**n, "view": "hints", "level": "hints"}]), [False, False])   # the marks, a miss's
        self.assertEqual(self.ok([f, {**n, "level": "test"}]), [False, True])   # the ladder's, not the help's
        self.assertEqual(self.ok([f, n, b, {**x, "view": "hints"}]), [False, True])
        self.assertEqual(self.ok([f, n, {**b, "help_level": "fade"}, x]), [False, True])   # not its error's
        self.assertEqual(self.ok([f, n, {**b, "help_level": None}, x]), [False, True])   # big, none
        self.assertEqual(self.ok([f, n, {**f, "label": "C", "first": False, "help_level": None}, {**n, "label": "C"}]),
                         [False, True])   # 8° at blind, none
        self.assertEqual(self.ok([f, n, {**f, "label": "C", "level": "hints", "help_level": None},
                                  {**n, "label": "C", "level": "hints"}]), [True, True])   # 8° on the marks: kept
        self.assertEqual(self.ok([f, n, {**b, "grade": "centred", "help_level": "learn"}]), [False, True])   # a centred one
        self.assertEqual(self.ok([f, n, {**b, "label": "D", "help_level": None}, {**x, "first": True}]), [True, True])   # moved on
        self.assertEqual(self.ok([f, {**n, "label": "next"}]), [False, False])   # the spot moved on

    def test_in_nadehelp(self) -> None:
        rows = [self.first, self.nudge]
        got = nadehelp.checks(rows)
        self.assertEqual(got[-2:], E.checks(rows))
        stuck = {"spot": 2, "label": "B", "first": True, "shown": False, "landed": False, "dpitch": None, "dyaw": None,
                 "help_level": "hints"}
        marks = {"spot": 2, "label": "B", "first": False, "landed": True, "view": "hints"}
        self.assertTrue(nadehelp.checks([stuck, marks, *rows])[0][1])   # an edge landing's help is no stray help_level
        self.assertFalse(nadehelp.checks([stuck, marks, {**self.first, "grade": "centred"}, self.nudge])[0][1])


if __name__ == "__main__":
    unittest.main()
