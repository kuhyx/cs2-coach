"""No shooting between reps (idea 1797519772-8): coach.safety and the xhair self-test's checks."""
from __future__ import annotations

import unittest

from coach import safety
from coach import xhairreplay as xr


def rep(idle: int = 0, fired: int = 0, armed: bool = False) -> dict:
    return {"result": "lost", "idle": idle, "idle_fired": fired, "idle_armed": armed}


class SafetyTest(unittest.TestCase):
    def test_safe(self) -> None:
        # the first rep may start armed (before his first held tick); every later pause may not
        self.assertTrue(safety.safe_ok([rep(armed=True), rep(), rep(idle=2)]))
        self.assertFalse(safety.safe_ok([rep(), rep(armed=True)]))
        self.assertFalse(safety.safe_ok([rep(), rep(fired=1)]))
        self.assertFalse(safety.safe_ok([rep()]))                          # one rep: no pause seen
        self.assertFalse(safety.safe_ok([rep(), {"result": "won"}]))       # an older plugin: no rows
        self.assertFalse(safety.safe_ok([rep(), {"event": "complete", "idle": 0}]))  # the end row is no rep

    def test_pressed(self) -> None:
        self.assertTrue(safety.pressed_ok([rep(), rep(idle=1)]))
        self.assertFalse(safety.pressed_ok([rep(), rep()]))
        self.assertFalse(safety.pressed_ok([{"event": "complete", "idle": 3}]))

    def test_in_xhair_checks(self) -> None:
        names = dict(xr.test_checks([rep(), rep(idle=1)]))
        ours = [n for n in names if "between reps" in n]
        self.assertEqual(len(ours), 2)
        self.assertTrue(all(names[n] for n in ours))


if __name__ == "__main__":
    unittest.main()
