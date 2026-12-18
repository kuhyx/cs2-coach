"""coach.plugclock: played.json, the plugin's clock."""
from __future__ import annotations

import json
import unittest

from coach import plugclock, serverdrills


class ClockTest(unittest.TestCase):
    """played.json: the plugin's clock counts his active minutes, the coach's way (kuhy, 2026-12-18:
    "minutes and time should ALWAYS be counted EVERYWHERE the SAME WAY, on map ...")."""

    def test_the_running_sessions_minutes_for_its_plugin(self) -> None:
        f = serverdrills.folder("peeks") / "played.json"
        plugclock.write({"drill": "peeks"}, {"active_min": 3}, 600.0)  # no server: none
        plugclock.write({"drill": "match", "server": "s"}, {"active_min": 3}, 600.0)
        plugclock.write({"drill": "peeks", "server": "s"}, {"active_min": 3}, 600.0)
        self.assertFalse(f.exists())  # no folder yet: the plugin keeps its own clock
        f.parent.mkdir(parents=True)
        plugclock.write({"drill": "peeks", "server": "s1"}, {"active_min": 3, "this_min": True}, 630.5)
        self.assertEqual(json.loads(f.read_text()),
                         {"session": "s1", "active_min": 3, "before": 2, "minute": 10, "t": 630.5})
        plugclock.write({"drill": "peeks", "server": "s1"}, {"active_min": 3, "this_min": False}, 690.0)
        self.assertEqual(json.loads(f.read_text())["before"], 3)
