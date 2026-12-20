import re
import unittest
from pathlib import Path

from coach import peeksight

CS = (Path(__file__).resolve().parent.parent / "plugins/PeekReplay/PeekReplay.Offset.cs").read_text()


def rep(label="a", p=1.0, y=-30.0, **kw):
    return {"session": "s", "map": "m", "label": label, "result": "lost", "sight_gt": 1.5,
            "sight_dpitch": p, "sight_dyaw": y} | kw


ROWS = [rep(), rep(p=2.0, y=-31.0), rep("b", -0.5, 4.0), rep("b", sight_gt=None, sight_dpitch=None, sight_dyaw=None),
        rep("b", 9.0, 9.0, result="timeout_afk")]
END = {"session": "s", "map": "m", "event": "timeup", "sight_avg": {"a": [1.5, -30.5, 2], "b": [-0.5, 4.0, 1]}}


class PeekSight(unittest.TestCase):
    def ok(self, rows):
        return [ok for _, ok in peeksight.checks(rows)]

    def test_constants_match_the_plugin(self):
        self.assertEqual(float(re.search(r"OnCrossDeg = (\d+)", CS).group(1)), peeksight.ON_CROSS_DEG)

    def test_avg_skips_away_and_unseen(self):
        self.assertEqual(peeksight.avg(ROWS), {"a": [1.5, -30.5, 2], "b": [-0.5, 4.0, 1]})
        self.assertEqual(peeksight.avg([{"result": "lost", "sight_dpitch": True, "sight_dyaw": 1}]), {})
        self.assertEqual(peeksight.avg([rep(label=None)]), {"": [1.0, -30.0, 1]})

    def test_told(self):
        self.assertEqual(peeksight.told(31.4), "LOST: he came 31° LEFT of your crosshair")
        self.assertEqual(peeksight.told(-12), "LOST: he came 12° RIGHT of your crosshair")
        self.assertEqual(peeksight.told(-1.9), "LOST: he came on your crosshair, no shot")

    def test_score_windows(self):
        rows = [rep(t=10.0), rep("b", t=50.0), {"event": "timeup", "t": 60.0}]
        self.assertEqual(peeksight.score(rows), {"sight_avg": {"a": [1.0, -30.0, 1], "b": [1.0, -30.0, 1]}})
        self.assertEqual(peeksight.score(rows, [(0.0, 20.0)], 0.0), {"sight_avg": {"a": [1.0, -30.0, 1]}})

    def test_checks_pass(self):
        self.assertEqual(self.ok([*ROWS, END]), [True, True])
        other = rep("c", session="old")  # another session's rep: not in this end row
        self.assertEqual(self.ok([other, *ROWS, END | {"sight_avg": {"a": [1.55, -30.45, 2.0], "b": [-0.5, 4.0, 1]}}]), [True, True])

    def test_checks_fail(self):
        self.assertEqual(self.ok([]), [False, False])
        self.assertFalse(self.ok([{"result": "lost", "sight_gt": None}, *ROWS])[0])  # no fields
        self.assertFalse(self.ok([rep(sight_gt=None)])[0])  # numbers without a sight
        self.assertFalse(self.ok([rep(sight_dyaw=None)])[0])  # a sight without numbers
        self.assertFalse(self.ok([rep(y=200.0)])[0])
        self.assertFalse(self.ok([rep(p=-95.0)])[0])
        self.assertFalse(self.ok([rep(sight_gt=None, sight_dpitch=None, sight_dyaw=None)])[0])  # none sighted
        self.assertFalse(self.ok(ROWS)[1])  # no end row
        for bad in ({"a": [1.5, -30.5, 2]}, {"a": [1.5, -30.5, 3], "b": [-0.5, 4.0, 1]},
                    {"a": [1.8, -30.5, 2], "b": [-0.5, 4.0, 1]}, {"a": [1.5, -30.0, 2], "b": [-0.5, 4.0, 1]},
                    {"a": [1.5, -30.5], "b": [-0.5, 4.0, 1]}, {"a": "x", "b": [-0.5, 4.0, 1]},
                    {"a": [1.5, None, 2], "b": [-0.5, 4.0, 1]}, None):
            self.assertFalse(self.ok([*ROWS, END | {"sight_avg": bad}])[1], bad)
        self.assertFalse(self.ok([*ROWS, END | {"map": "x"}])[1])  # no rep of its session and map


if __name__ == "__main__":
    unittest.main()
