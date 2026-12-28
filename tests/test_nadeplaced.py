import unittest

from coach import nadeplaced, nadereview

UP = {"ask": [-51.84, 41.6], "queued": [-51.84, 41.6], "next": [-51.84, 41.6], "view": [-51.9, 41.6], "body": 0.0, "sets": 1, "try": 1}
READS = [[p, p, 0.0, p] for p in nadeplaced.PITCHES] + [[-75.0, -75.0, -75.0, -75.0]]
TEST = {"event": "view_test", "reads": READS}


def fault(**kw) -> dict:
    return {"event": "view_fault", "spot": 1, "label": "A (held)", "level": "learn", "try": 1, "placed": UP | {"sets": 3, "body": -51.8}} | kw


def thrown(**kw) -> dict:
    return {"spot": 1, "label": "A (held)", "level": "learn", "landed": True, "result": "landed", "how": "landed", "view": "learn",
            "drift": [0.0, 0.0], "placed": UP} | kw


class TestPlaced(unittest.TestCase):
    def test_a_drift_is_his_only_on_a_view_that_was_read_back(self) -> None:
        self.assertTrue(nadeplaced.his(thrown()))
        self.assertFalse(nadeplaced.his(thrown(placed={"later": {}})))
        self.assertFalse(nadeplaced.his(thrown(placed=UP | {"body": None})))   # not read: maybe tilted, not known to be his
        self.assertFalse(nadeplaced.his({}))

    def test_held(self) -> None:
        self.assertTrue(nadeplaced.held(UP))
        self.assertFalse(nadeplaced.held(None))
        self.assertFalse(nadeplaced.held(UP | {"queued": None}))
        self.assertFalse(nadeplaced.held(UP | {"queued": [0.0, 41.6]}))   # his client was sent another pitch
        self.assertFalse(nadeplaced.held(UP | {"view": [-46.2, 41.6]}))
        self.assertFalse(nadeplaced.held(UP | {"body": -51.8}))   # the review's Arch throws
        self.assertFalse(nadeplaced.held(UP | {"body": None}))

    def test_checks(self) -> None:
        def ok(*rows: dict) -> list[bool]:
            return [good for _, good in nadeplaced.checks(list(rows), " (held)")]
        self.assertEqual(ok(TEST, fault(), thrown()), [True] * 4)
        self.assertEqual(ok(), [False] * 4)
        tilted = {**TEST, "reads": [[p, p, p, p] for p in nadeplaced.PITCHES] + READS[-1:]}
        self.assertEqual(ok(tilted, fault(), thrown())[0], False)
        blind = {**TEST, "reads": [*READS[:-1], [-75.0, -75.0, 0.0, -75.0]]}
        self.assertEqual(ok(blind, fault(), thrown())[:2], [True, False])
        self.assertEqual(ok(TEST, fault(), thrown(placed=UP | {"body": -51.8}))[2:], [False, False])
        gone_on = thrown(drift=None, placed=UP | {"sets": 3, "body": -51.8})   # two faults in a row, then it counts: no drift
        self.assertEqual(ok(TEST, fault(), thrown(), gone_on)[2], False)
        own = thrown(drift=None, placed=UP | {"queued": [0.0, 41.6], "view": [-12.0, 41.6]})   # his own aim: not judged
        self.assertEqual(ok(TEST, fault(), thrown(), own), [True] * 4)
        self.assertEqual(ok(TEST, fault(placed=None), thrown())[3], False)
        self.assertEqual(ok(TEST, fault(), thrown(label="B"))[3], False)   # never thrown again
        self.assertEqual(ok(TEST, fault(), thrown(placed=UP | {"try": 2}))[3], False)   # it cost him a try
        self.assertEqual(ok(TEST, fault(), thrown(level="hints"))[3], False)   # or his level

    def test_the_review_counts_the_faults_and_no_drift_from_before(self) -> None:
        old = thrown(drift=[5.6, 0.1], placed={"later": {}})
        got = nadereview.throws([old, thrown(drift=[0.7, 0.0]), fault()])
        self.assertEqual((got["view_faults"], got["throws"], got["exact_angle_throws"]), (1, 2, 2))
        self.assertEqual((got["drifted"], got["max_drift"]), (1, 0.7))
        self.assertEqual(nadereview.throws([old])["max_drift"], None)
