import unittest

from coach import peeknadeuse
from coach.peeknadeuse import NADE_UNUSED

NONE = {"nade_spot": False, "nades": [], "nade_used": False, "nade_kind": None, "nade_t": None, "nade_land": None,
        "nade_useful": False, "blind_s": None, "throw_to_contact_s": None, "throw_rearm_s": None}
THROWN = NONE | {"nade_spot": True, "nades": ["weapon_flashbang"], "nade_used": True, "nade_kind": "flashbang", "nade_t": 0.3,
                 "nade_land": [1.0, 2.0, 3.0], "nade_useful": True, "blind_s": 2.4, "throw_to_contact_s": 0.5, "throw_rearm_s": 0.6}


def rep(result: str, counted: bool, **kw) -> dict:
    return NONE | {"result": result, "counted": counted} | kw


class NadeUse(unittest.TestCase):
    def ok(self, reps):
        return [ok for _, ok in peeknadeuse.checks(reps)]

    def test_all_pass(self):
        reps = [rep("won", True), rep("lost", False, nade_spot=True, nades=["weapon_molotov"]) | {"result": NADE_UNUSED},
                rep("won", True) | THROWN | {"test_nade": True}, rep("lost", False) | THROWN]
        self.assertEqual(self.ok(reps), [True, True, True])
        self.assertEqual([n for n, _ in peeknadeuse.checks(reps)], [peeknadeuse.LOGGED, peeknadeuse.RULE, peeknadeuse.STAGED])

    def test_logged(self):
        self.assertFalse(self.ok([])[0])
        for bad in ({"nades": None}, {"blind_s": "x"}, {"nade_useful": True}, {"throw_rearm_s": 0.4}):
            self.assertFalse(self.ok([rep("won", True) | bad])[0], bad)
        r = rep("won", True)
        del r["throw_rearm_s"]
        self.assertFalse(self.ok([r])[0])
        self.assertEqual(self.ok([{"result": "won"}])[0], False)  # an old row without the fields: none taken

    def test_rule(self):
        self.assertFalse(self.ok([rep("won", True, nade_spot=True)])[1])  # a dry win counted
        self.assertFalse(self.ok([rep("lost", False, nade_spot=True)])[1])  # unthrown death left "lost"
        self.assertFalse(self.ok([rep(NADE_UNUSED, False)])[1])  # not a nade spot
        self.assertFalse(self.ok([rep(NADE_UNUSED, True, nade_spot=True)])[1])
        self.assertTrue(self.ok([rep("won", False, nade_spot=True), rep("won", True) | THROWN])[1])

    def test_staged(self):
        self.assertFalse(self.ok([rep("won", True) | THROWN])[2])
        self.assertFalse(self.ok([rep("won", True) | THROWN | {"test_nade": True, "blind_s": 0.5}])[2])
