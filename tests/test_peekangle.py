import unittest

from coach import peekangle
from coach.peekangle import SMOKE_LINE_U

ROW = {"nade_spot": False, "nade_used": False, "nade_kind": None, "nade_useful": False, "util_thrown": [], "smoke_line_dist": None}
SMOKE = ROW | {"nade_spot": True, "nade_used": True, "nade_kind": "smokegrenade", "nade_useful": True,
               "util_thrown": ["smokegrenade"], "smoke_line_dist": 12.5}


class Angle(unittest.TestCase):
    def ok(self, reps):
        return [ok for _, ok in peekangle.checks(reps)]

    def test_all_pass(self):
        reps = [ROW, SMOKE | {"test_smoke": True},
                ROW | {"nade_spot": True, "nade_used": True, "nade_kind": "hegrenade", "util_thrown": ["hegrenade", "smokegrenade"],
                       "smoke_line_dist": 400.0, "nade_useful": True}]  # the HE was the useful one
        self.assertEqual(self.ok(reps), [True, True, True])
        self.assertEqual([n for n, _ in peekangle.checks(reps)], [peekangle.LOGGED, peekangle.RULE, peekangle.STAGED])

    def test_logged(self):
        self.assertEqual(self.ok([]), [False, False, False])
        self.assertEqual(self.ok([{"result": "won"}]), [False, False, False])  # no nade fields at all
        for bad in ({"util_thrown": None}, {"smoke_line_dist": "x"}, {"smoke_line_dist": True}, {"smoke_line_dist": -1},
                    {"util_thrown": ["hegrenade"]},  # thrown, not nade_used
                    {"nade_used": True},  # used, nothing in util_thrown
                    {"nade_used": True, "nade_kind": "flashbang", "util_thrown": ["hegrenade"]}):  # not the first throw
            self.assertFalse(self.ok([ROW | bad])[0], bad)
        r = dict(ROW)
        del r["smoke_line_dist"]
        self.assertFalse(self.ok([r])[0])
        r = dict(ROW)
        del r["util_thrown"]
        self.assertFalse(self.ok([r])[0])

    def test_rule(self):
        self.assertFalse(self.ok([SMOKE | {"smoke_line_dist": None}])[1])
        self.assertFalse(self.ok([SMOKE | {"smoke_line_dist": SMOKE_LINE_U + 1}])[1])
        self.assertTrue(self.ok([SMOKE | {"smoke_line_dist": SMOKE_LINE_U}])[1])
        self.assertTrue(self.ok([SMOKE | {"nade_useful": False, "smoke_line_dist": 900.0}])[1])  # a dry peek, not useful

    def test_staged(self):
        self.assertFalse(self.ok([SMOKE])[2])  # not the staged rep
        self.assertFalse(self.ok([SMOKE | {"test_smoke": True, "nade_useful": False}])[2])
        self.assertFalse(self.ok([SMOKE | {"test_smoke": True, "util_thrown": ["flashbang"]}])[2])
        self.assertFalse(self.ok([SMOKE | {"test_smoke": True, "smoke_line_dist": SMOKE_LINE_U + 1}])[2])
        self.assertFalse(self.ok([SMOKE | {"test_smoke": True, "smoke_line_dist": None}])[2])
        self.assertTrue(self.ok([SMOKE | {"test_smoke": True}])[2])
