"""The xhair drill's "slow" reps say why (idea 1797606364-3): coach.xhairslow."""
from __future__ import annotations

import unittest

from coach import xhairreplay as xr
from coach import xhairscore, xhairslow
from coach.duelmath import MAX_SPEED

CHECK = ("the gun's accurate speed (still_limit) logged; speed_on and stopped_ms agree, stopped_ms null only "
         "while over it (the test bot's crosshair never gets onto his head, so they stay null)")


def rep(on: float | None, ms: float | None, trig: float | None = 0.2, lim: float = 81.6) -> dict:
    return {"result": "won", "spot": 1, "trigger_s": trig, "speed_on": on, "stopped_ms": ms, "still_limit": lim}


class SlowTest(unittest.TestCase):
    def test_plugin_table_is_the_coach_table(self) -> None:
        self.assertEqual(xhairslow.plugin_table(), MAX_SPEED)

    def test_row_ok(self) -> None:
        self.assertTrue(xhairslow.row_ok(rep(None, None, None)))             # never on his head
        self.assertTrue(xhairslow.row_ok(rep(10.0, 258.0)))                  # stopped, waited
        self.assertTrue(xhairslow.row_ok(rep(150.0, None)))                  # still moving
        self.assertFalse(xhairslow.row_ok(rep(None, 5.0)))                   # a time with no speed
        self.assertFalse(xhairslow.row_ok(rep(150.0, 300.0)))                # moving but "stopped"
        self.assertFalse(xhairslow.row_ok(rep(10.0, None)))                  # under the limit, no time
        self.assertFalse(xhairslow.row_ok(rep(10.0, -1.0)))
        self.assertFalse(xhairslow.row_ok(rep(10.0, "x")))                   # type: ignore[arg-type]
        self.assertFalse(xhairslow.row_ok({"speed_on": 10.0, "stopped_ms": 3.0}))  # no limit logged

    def test_checks(self) -> None:
        self.assertEqual(xhairslow.checks([rep(10.0, 258.0), rep(150.0, None)]), [(CHECK, True)])
        self.assertTrue(xhairslow.checks([rep(None, None, None)])[0][1])     # the bot never on his head: limit only
        self.assertFalse(xhairslow.checks([{"result": "won"}])[0][1])        # no limit logged
        self.assertFalse(xhairslow.checks([rep(10.0, 258.0), rep(150.0, 300.0)])[0][1])
        self.assertFalse(xhairslow.checks([])[0][1])
        self.assertIn(CHECK, dict(xr.test_checks([])))

    def test_spot_median(self) -> None:
        rs = [rep(10.0, 100.0), rep(10.0, 300.0), rep(150.0, None), rep(10.0, 200.0)]
        self.assertEqual(xhairscore.spots(rs)["1"]["stopped_ms"], 200.0)
        self.assertIsNone(xhairscore.spots([rep(150.0, None)])["1"]["stopped_ms"])


if __name__ == "__main__":
    unittest.main()
