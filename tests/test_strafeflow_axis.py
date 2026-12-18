"""coach.strafeflowaxis: a big, separate cue and a locked axis (review 1797522918)."""
from __future__ import annotations

import unittest

from coach import strafeflow as F
from coach import strafeflowaxis as A
from tests.test_strafeflow import TURNED, played, stop


class AxisChecksTest(unittest.TestCase):
    def failed(self, rs: list[dict]) -> list[str]:
        return [name for name, ok in A.test_checks(rs) if not ok]

    def test_the_self_test_turns_once_and_sees_a_big_stop(self) -> None:
        good = played()
        self.assertEqual(self.failed(good), [])
        self.assertTrue(A.turned(TURNED))
        self.assertFalse(A.turned(stop("clean", 1)))
        told = "turned 15° off the start, he was told once to keep his crosshair still"
        measured = "his view was measured from the axis locked at the start"
        big = "the cue showed alone in big text: STOP, red"
        self.assertEqual(self.failed([r for r in good if not A.turned(r)]), [])  # the e2e gets stop rows only
        self.assertEqual(self.failed([{**r, "turns": 2} if r.get("stop") == 12 else r for r in good]), [told])
        self.assertEqual(self.failed([{**r, "turns": 1} if r.get("stop") == 7 else r for r in good]), [told])
        self.assertEqual(self.failed([{**r, "turns": 0} for r in good]), [told])
        followed = [{**r, "yaw_off": 0} if "yaw_off" in r and not A.turned(r) else r for r in good]
        self.assertEqual(self.failed(followed), [measured])  # the axis turned with his view
        self.assertEqual(self.failed([{**r, "yaw_off": None} if r.get("stop") == 1 else r for r in good]), [measured])
        self.assertEqual(self.failed([r for r in good if not 7 < (r.get("stop") or 0) <= 10]), [told, measured])
        small = [{**r, "cue_big": None} if r.get("stop") == 2 else r for r in good]
        self.assertEqual(self.failed(small), [big])
        green = [{**r, "cue_big": "STOP #00ff00"} if r.get("stop") == 2 else r for r in good]
        self.assertEqual(self.failed(green), [big])
        selfbig = [{**r, "cue_big": "4 #ffffff"} if r.get("pace") == "self" else r for r in good]
        self.assertEqual(self.failed(selfbig), ["self pace kept no big cue"])
        self.assertEqual(self.failed([]), [told, measured, big, "self pace kept no big cue"])
        self.assertEqual([n for n, ok in F.test_checks(good) if not ok], [])


if __name__ == "__main__":
    unittest.main()
