import unittest

from coach import peeknadefight
from coach.peeknadefight import PEEKED

ROW = {"nade_spot": False, "burst_dist": None, "result": "won", "counted": True}


class NadeFight(unittest.TestCase):
    def ok(self, reps):
        return [ok for _, ok in peeknadefight.checks(reps)]

    def test_all_pass(self):
        reps = [ROW, ROW | {"nade_spot": True, "nade_kind": "hegrenade", "nade_useful": True, "burst_dist": 120.5},
                ROW | {"result": PEEKED, "counted": False, "test_fight": True}]
        self.assertEqual(self.ok(reps), [True, True, True])
        self.assertEqual([n for n, _ in peeknadefight.checks(reps)], [peeknadefight.LOGGED, peeknadefight.RULE, peeknadefight.STAGED])

    def test_logged(self):
        self.assertEqual(self.ok([]), [False, False, False])
        self.assertEqual(self.ok([{"result": "won"}]), [False, False, False])  # no nade fields at all
        for bad in ({"burst_dist": "x"}, {"burst_dist": True}, {"burst_dist": -1}):
            self.assertFalse(self.ok([ROW | bad])[0], bad)
        r = dict(ROW)
        del r["burst_dist"]
        self.assertFalse(self.ok([r])[0])

    def test_rule(self):
        self.assertFalse(self.ok([ROW | {"result": PEEKED}])[1])  # counted
        he = ROW | {"nade_kind": "hegrenade", "nade_useful": True}
        self.assertFalse(self.ok([he])[1])  # no burst
        self.assertFalse(self.ok([he | {"burst_dist": 301.0}])[1])
        self.assertTrue(self.ok([he | {"burst_dist": 300}])[1])
        self.assertTrue(self.ok([ROW | {"nade_kind": "molotov", "nade_useful": True}])[1])  # the fire hurt him

    def test_staged(self):
        self.assertFalse(self.ok([ROW | {"test_fight": True}])[2])
        self.assertFalse(self.ok([ROW | {"result": PEEKED, "counted": False}])[2])
