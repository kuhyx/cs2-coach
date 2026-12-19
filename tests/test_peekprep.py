import unittest

from coach import peekprep
from coach.peekprep import NO_UTIL

NONE = {"prep": False, "prep_s": None, "throw_to_peek_s": None, "rifle_before_seen": None, "nade_used": False}
PREP = {"prep": True, "prep_s": 0.3, "throw_to_peek_s": 0.8, "rifle_before_seen": True, "nade_used": True}
DRY = NONE | {"prep": True, "prep_s": 4.0, "result": NO_UTIL, "counted": False, "test_dry": True}


def rep(result: str, counted: bool, **kw) -> dict:
    return NONE | {"result": result, "counted": counted} | kw


class Prep(unittest.TestCase):
    def ok(self, reps):
        return [ok for _, ok in peekprep.checks(reps)]

    def test_all_pass(self):
        reps = [rep("won", True), DRY, rep("won", True) | PREP | {"test_nade": True}, rep("lost", False) | PREP]
        self.assertEqual(self.ok(reps), [True, True, True])
        self.assertEqual([n for n, _ in peekprep.checks(reps)], [peekprep.LOGGED, peekprep.RULE, peekprep.STAGED])

    def test_logged(self):
        self.assertFalse(self.ok([])[0])
        self.assertFalse(self.ok([{"result": "won", "prep": None, "prep_s": None, "throw_to_peek_s": None, "rifle_before_seen": None}])[0])
        for bad in ({"prep_s": 1.0}, {"rifle_before_seen": False}, {"prep": True}, {"prep": True, "prep_s": 5.0},
                    {"prep": True, "prep_s": 1.0, "throw_to_peek_s": "x"}):
            self.assertFalse(self.ok([rep("won", True) | bad])[0], bad)
        r = rep("won", True)
        del r["throw_to_peek_s"]
        self.assertFalse(self.ok([r])[0])

    def test_rule(self):
        self.assertFalse(self.ok([rep(NO_UTIL, False)])[1])  # not a Prep rep
        self.assertFalse(self.ok([DRY | {"counted": True}])[1])
        self.assertFalse(self.ok([rep("won", True) | PREP | {"rifle_before_seen": False}])[1])
        self.assertFalse(self.ok([rep("won", True) | PREP | {"nade_used": False}])[1])
        self.assertTrue(self.ok([rep("won", False) | PREP | {"rifle_before_seen": False}])[1])

    def test_staged(self):
        thrown = rep("won", True) | PREP | {"test_nade": True}
        self.assertFalse(self.ok([thrown])[2])  # no dry rep
        self.assertFalse(self.ok([thrown, DRY])[2])  # the throw before it
        self.assertFalse(self.ok([DRY | {"prep_s": 2.0}, thrown])[2])
        self.assertFalse(self.ok([DRY | {"result": "lost"}, thrown])[2])
        self.assertFalse(self.ok([DRY, thrown | {"prep_s": 4.0}])[2])
        self.assertTrue(self.ok([DRY, thrown])[2])
