"""coach.strafeflowding: a sound for each result at his own pace (review 1797861550)."""
from __future__ import annotations

import unittest

from coach import strafeflowding as D
from tests.test_strafeflow import own

DING = "self pace: each stop played its result's sound, one for clean, another for the rest"


class DingTest(unittest.TestCase):
    def failed(self, rs: list[dict]) -> list[str]:
        return [name for name, ok in D.test_checks(rs) if not ok]

    def test_clean_and_the_rest_sound_different(self) -> None:
        self.assertNotEqual(D.CLEAN, D.MISS)
        self.assertEqual([D.sound_for({"clean": c}) for c in (True, False)], [D.CLEAN, D.MISS])
        self.assertEqual(D.sound_for({"result": "late_tap"}), D.MISS)

    def test_the_self_test_s_stops_each_played_theirs(self) -> None:
        good = own()
        self.assertEqual(self.failed(good), [])
        self.assertEqual(self.failed([]), [DING])
        self.assertEqual(self.failed([{**r, "sounds": 0} if i == 1 else r for i, r in enumerate(good)]), [DING])
        self.assertEqual(self.failed([{**r, "sounds": None} if i == 1 else r for i, r in enumerate(good)]), [DING])
        self.assertEqual(self.failed([{**r, "sound": D.CLEAN} for r in good]), [DING])
        self.assertEqual(self.failed([r for r in good if r["clean"]]), [DING])  # one kind only

    def test_the_plugin_plays_the_same_sounds(self) -> None:
        from pathlib import Path
        cs = (Path(__file__).parents[1] / "plugins/StrafeFlow/StrafeFlow.Ding.cs").read_text()
        self.assertIn(f'CleanDing = "{D.CLEAN}"', cs)
        self.assertIn(f'MissDing = "{D.MISS}"', cs)


if __name__ == "__main__":
    unittest.main()
