import unittest

from coach import peekutilfirst

ROW = {"nade_spot": False, "nade_used": False, "nade_useful": False, "nade_t": None, "first_shot_t": 1.2,
       "util_first": False, "nade_land_dist": None, "result": "won", "counted": True}
UTIL = ROW | {"nade_spot": True, "nade_used": True, "nade_useful": True, "nade_t": 0.31, "first_shot_t": 4.25,
              "util_first": True, "nade_land_dist": 52.4}


class UtilFirst(unittest.TestCase):
    def ok(self, reps):
        return [ok for _, ok in peekutilfirst.checks(reps)]

    def test_all_pass(self):
        reps = [ROW, UTIL | {"test_nade": True}, UTIL | {"first_shot_t": None}]
        self.assertEqual(self.ok(reps), [True, True, True])
        self.assertEqual([n for n, _ in peekutilfirst.checks(reps)],
                         [peekutilfirst.LOGGED, peekutilfirst.RULE, peekutilfirst.STAGED])

    def test_logged(self):
        self.assertEqual(self.ok([]), [False, False, False])
        self.assertEqual(self.ok([{"result": "won"}]), [False, False, False])  # no nade fields at all
        for bad in ({"util_first": None}, {"nade_land_dist": -1}, {"nade_land_dist": True}, {"nade_land_dist": 3.0},
                    {"util_first": True}):
            self.assertFalse(self.ok([ROW | bad])[0], bad)
        r = dict(ROW)
        del r["nade_land_dist"]
        self.assertFalse(self.ok([r])[0])
        dry = UTIL | {"counted": False, "util_first": False}
        self.assertFalse(self.ok([dry])[0])  # useful before his shot: util first
        self.assertTrue(self.ok([dry | {"first_shot_t": 0.2}])[0])  # shot first
        self.assertFalse(self.ok([UTIL | {"first_shot_t": 0.2}])[0])
        self.assertFalse(self.ok([UTIL | {"first_shot_t": "x"}])[0])
        self.assertFalse(self.ok([UTIL | {"nade_t": None}])[0])
        for either in (True, False):  # thrown and shot in the same 0.01 s
            self.assertTrue(self.ok([UTIL | {"first_shot_t": 0.31, "util_first": either}])[0])

    def test_rule(self):
        self.assertFalse(self.ok([UTIL | {"util_first": False, "first_shot_t": 0.2}])[1])  # counted, shot first
        self.assertTrue(self.ok([UTIL | {"util_first": False, "first_shot_t": 0.2, "counted": False}])[1])

    def test_staged(self):
        self.assertFalse(self.ok([UTIL])[2])  # not the staged rep
        self.assertFalse(self.ok([UTIL | {"test_nade": True, "nade_land_dist": None}])[2])
        self.assertFalse(self.ok([UTIL | {"test_nade": True, "util_first": False}])[2])
