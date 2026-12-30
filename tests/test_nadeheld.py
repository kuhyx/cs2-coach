import unittest

from coach import nadeaim, nadebias, nadeheld, nadereview, nadevz

FREE = {"at": {}, "later": {"move": "WALK/WALK", "ground": True, "ground_ent": True, "duck": 0.0, "ducked": False},
        "floor": 2.0, "jump": [6.0, 180.0]}


def held(**kw) -> dict:
    return {"event": "jump_blocked", "jump_blocked": True, "spot": 1, "label": "A (held)", "level": 2, "try": 0,
            "jump_ms": -16.0, "vz": 0, "rise": 0.0, "placed": FREE} | kw


def thrown(**kw) -> dict:
    return {"spot": 1, "label": "A (held)", "level": 2, "try": 0, "first": True, "landed": True, "result": "landed",
            "view": "blind", "placed": FREE} | kw


class TestHeld(unittest.TestCase):
    def test_stage_and_count(self) -> None:
        self.assertEqual(nadeheld.stage({"label": "A", "how": "throw", "x": 1}), {"label": "A (held)", "how": "jumpthrow", "x": 1, "vz_ok": nadevz.TEST_IN})
        rows = [held(), thrown(), "junk", {"event": "complete"}]
        self.assertEqual(nadeheld.blocked(rows), [rows[0]])
        self.assertEqual(nadeheld.count(rows), 1)

    def test_free_and_jumped(self) -> None:
        self.assertTrue(nadeheld.free(FREE))
        self.assertTrue(nadeheld.free({"later": {**FREE["later"], "duck": None}}))
        self.assertFalse(nadeheld.free(None))
        self.assertFalse(nadeheld.free({}))
        self.assertFalse(nadeheld.free({"later": {**FREE["later"], "move": "NONE/NONE"}}))
        self.assertFalse(nadeheld.free({"later": {**FREE["later"], "ground_ent": False}}))
        self.assertFalse(nadeheld.free({"later": {**FREE["later"], "duck": 0.5}}))
        self.assertFalse(nadeheld.free({"later": {**FREE["later"], "ducked": True}}))
        self.assertTrue(nadeheld.jumped(FREE))
        self.assertFalse(nadeheld.jumped("x"))
        self.assertFalse(nadeheld.jumped({"jump": [6.0]}))
        self.assertFalse(nadeheld.jumped({"jump": [0.5, 180.0]}))
        self.assertFalse(nadeheld.jumped({"jump": [6.0, 50.0]}))

    def test_checks(self) -> None:
        good = [thrown(label="B"), held(), thrown()]
        self.assertEqual([ok for _, ok in nadeheld.checks(good)][:2], [True, True])
        self.assertEqual([ok for _, ok in nadeheld.checks([held(), thrown(label="B")])][0], False)   # never thrown again
        self.assertEqual([ok for _, ok in nadeheld.checks([held(), thrown(level=3)])][0], False)
        self.assertEqual([ok for _, ok in nadeheld.checks([held() | {"try": 1}, thrown(first=False)])][0], True)   # "try" kept
        self.assertEqual([ok for _, ok in nadeheld.checks([held(), thrown(first=False)])][0], False)
        self.assertEqual([ok for _, ok in nadeheld.checks([held(vz=80), thrown()])][0], False)
        self.assertEqual([ok for _, ok in nadeheld.checks([held(result="missed"), thrown()])][0], False)
        self.assertEqual([ok for _, ok in nadeheld.checks([])], [False] * 10)   # 3 of them nadevz.session, 4 nadeplaced
        late = thrown(landed=False, vz=nadevz.TEST_VZ, jump_ms=60.0, why="aim 20° more RIGHT")
        self.assertEqual(nadeheld.checks([held(), late])[2][1], True)   # coach.nadevz.inside on the copy
        stuck = thrown(how="stuck", placed=None)
        self.assertEqual(nadeheld.checks([held(), thrown(), stuck])[1][1], True)   # a stuck row was never thrown
        self.assertEqual(nadeheld.checks([held(), thrown(placed={**FREE, "jump": None})])[1][1], False)

    def test_left_out(self) -> None:
        rows = [held(view="blind"), thrown()]
        got = nadereview.throws(rows)
        self.assertEqual((got["jump_blocked"], got["throws"]), (1, 1))
        self.assertEqual(nadebias.blind(rows), rows[1:])
        self.assertEqual(nadeaim.expected(rows)[0], None)
