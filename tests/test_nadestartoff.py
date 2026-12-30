"""coach.nadestartoff: the turned start of a blind throw (the plugin's StartOff.cs)."""
from __future__ import annotations

import unittest

from coach import nadereview, nadestartoff


def row(view: str, yaw: float, off: float | None = None, **more: object) -> dict:
    ask = [0.0, yaw]
    return {"spot": 1, "label": "A", "view": view, "result": "landed", "landed": True, "start_off": off,
            "shown": False, "dyaw": -2.0, "placed": {"ask": ask, "queued": ask, "view": ask}} | more


class StartOffTest(unittest.TestCase):
    def test_evidence(self) -> None:
        rows = [row("blind", 0, 40.0), row("blind", 0, -40.0, landed=False, dyaw=4.0),
                row("blind", 0, dyaw=None), row("blind", 0, how="stuck"), row("blind", 0, shown=True),
                row("fade", 0), {"view": "blind", "event": "x"}]
        self.assertEqual(nadestartoff.evidence(rows), {"blind_start": {
            "turned": {"throws": 2, "landed": 1, "mean_abs_dyaw": 3.0},
            "straight": {"throws": 1, "landed": 1, "mean_abs_dyaw": None}}})
        self.assertEqual(nadestartoff.evidence([row("blind", 0)]), {})   # an older session
        self.assertIn("blind_start", nadereview.throws(rows[:1]))

    def test_checks(self) -> None:
        good = [row("hints", 170.0), row("learn", 171.0),
                row("blind", -150.0, 40.0), row("blind", 130.0, -40.0)]
        self.assertEqual([ok for _, ok in nadestartoff.checks([*good, {"event": "lap"}])], [True, True, True])
        tilted = row("blind", -150.0, 40.0, placed={"ask": [5.0, -150.0]})
        self.assertFalse(nadestartoff.checks([*good, tilted])[0][1])
        self.assertFalse(nadestartoff.checks([*good, row("blind", 0, placed=None)])[0][1])
        self.assertFalse(nadestartoff.checks(good[:3])[1][1])   # one side only
        self.assertFalse(nadestartoff.checks([*good, row("fade", 170.0, 40.0)])[1][1])
        self.assertFalse(nadestartoff.checks([*good, row("blind", -140.0, 40.0)])[2][1])   # not from facing
        self.assertFalse(nadestartoff.checks([*good, row("learn", -150.0)])[2][1])   # on the aim
        self.assertFalse(nadestartoff.checks([])[0][1])


if __name__ == "__main__":
    unittest.main()
