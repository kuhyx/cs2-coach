"""coach.strafeflow: the flow drill's sound cues and its ms-to-stop trend (review 1797520644)."""
from __future__ import annotations

import unittest

from coach import strafeflow as F
from tests.test_strafeflow import played, stop


class TrendTest(unittest.TestCase):
    def test_median_per_ten_stops_as_the_end_screen_shows_it(self) -> None:
        rs = [stop("slow", 0, 300 - 10 * i) for i in range(10)] + [stop("clean", 1, 101), stop("clean", 2, 110),
                                                                     stop("late", 0, None)]
        self.assertEqual(F.TREND_EVERY, 10)
        self.assertEqual(F.trend_ms(rs), [255, 105])   # 260 and 250: their mean; 101 and 110: rounded down
        self.assertEqual(F.trend_ms([stop("late", 0, None)] * 3 + [stop("clean", 1, 90.5)]), [None])
        self.assertEqual(F.trend_ms([]), [])
        self.assertEqual(F.score(rs + [{"t": 200.0, "event": "complete", "stops": 13}])["trend_ms"], [255, 105])


class SoundCheckTest(unittest.TestCase):
    def test_every_cue_must_have_played_its_sound(self) -> None:
        name = "every cue played its sound (run and STOP)"
        good = played()
        self.assertTrue(dict(F.test_checks(good))[name])
        silent = [*good[:-1], {**good[-1], "sounds": 1}]
        self.assertEqual([n for n, ok in F.test_checks(silent) if not ok], [name])
        self.assertFalse(dict(F.test_checks([]))[name])


if __name__ == "__main__":
    unittest.main()
