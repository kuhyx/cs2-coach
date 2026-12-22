import unittest

from coach import nadeswitch as ns

A = "A" + ns.SWITCH


def row(label: str = A, **kw) -> dict:
    return {"label": label, "landed": True, "how": "burst", "tech_switch": False} | kw


class TestSwitch(unittest.TestCase):
    def test_texts(self) -> None:
        self.assertEqual(ns.stand(139.4), "STAND-STILL lineup: you jumped (up 139 u/s)")
        self.assertEqual(ns.jump(-3.0), "JUMPTHROW: you didn't jump (up 0 u/s)")
        self.assertEqual(ns.jump(12.0), "JUMPTHROW: you didn't jump (up 12 u/s)")

    def test_order(self) -> None:
        self.assertEqual(ns.order([0, 1], [False, True], []), [0, 1])
        self.assertEqual(ns.order([0, 1], [False, True], [5]), [0, 1])   # no such lineup
        self.assertEqual(ns.order([0, 1], [False, True], [0]), [1, 0])   # Ramp after Cart
        self.assertEqual(ns.order([2], [False, True, False], [0]), [2, 1, 0])   # it and a lead pulled in
        self.assertEqual(ns.order([0, 1], [False, False], [0]), [1, 0])   # no other type: last
        self.assertEqual(ns.order([0, 1, 2], [False, False, True], [0, 1]), [2, 0, 1])   # one lead each

    def test_stage(self) -> None:
        self.assertEqual(ns.stage({"label": "A", "x": 1}, []), {"label": A, "x": 1})
        flash = {"label": "CT A " + ns.FLASH + " (stand still)", "nade": "flashbang"}
        spots = [{"label": "CT A " + ns.FLASH, "nade": "smokegrenade"}, flash]
        self.assertEqual(ns.stage({"label": "A"}, spots), {**flash, "label": flash["label"] + ns.SWITCH})

    def test_checks(self) -> None:
        first = row(landed=False, vz=ns.TEST_VZ, why=ns.stand(ns.TEST_VZ) + " · aim 1° HIGHER")
        good = [first, row("B"), row(retest_why="lap", tech_switch=True), {"label": "C", "how": "stuck"}]
        self.assertEqual([ok for _, ok in ns.checks(good)], [True, True])
        self.assertEqual([ok for _, ok in ns.checks([row("B")])], [False, False])
        self.assertEqual([ok for _, ok in ns.checks([first, row("B", tech_switch=True)])], [True, False])   # the wrong row
        self.assertEqual([ok for _, ok in ns.checks([first, row(retest_why="lap", tech_switch=True)])], [True, False])   # after itself
        self.assertEqual([ok for _, ok in ns.checks([first, row("B"), row(retest_why="lap", tech_switch=True), {"label": "D"}])],
                         [True, False])   # a row without the field
        self.assertEqual([ok for _, ok in ns.checks([row(landed=False, vz=0.0, why="x")])], [False, False])
