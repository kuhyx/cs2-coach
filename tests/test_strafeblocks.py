"""The strafe taps play their day in one session per map
(review 1797772856: a 70-minute session of a 10-minute drill, need_min 70; he played 8.5 and it could not pass).
The flow leads in once, before the first block; a short session's active minutes still count for the day."""
from __future__ import annotations

import json
import tempfile
import unittest
from dataclasses import replace
from datetime import date
from pathlib import Path
from unittest import mock

from coach import blocks, drillplan, history, leadin, refill, serverdrills

DAY = "2026-12-23"  # a Wednesday: the strafe day, 39' (the flow 5, the taps 34)


class StrafeBlocksTest(unittest.TestCase):
    def setUp(self) -> None:
        self.drills = {d["id"]: d for d in drillplan.read()["drills"]}

    def cut(self, left: int, *played: str) -> tuple:
        with mock.patch.object(blocks, "maps", return_value=["de_mirage", "de_dust2"]), \
                mock.patch.object(blocks.history, "played_maps", return_value=list(played)):
            return blocks.cut(self.drills["strafe"], left, DAY)

    def test_its_card_says_one_session_per_map(self) -> None:
        self.assertIn("one session per map", self.drills["strafe"]["rules"])

    def test_the_flow_once_then_the_taps_once_per_map(self) -> None:
        with mock.patch.object(leadin.today, "slot", return_value=(39, DAY)), \
                mock.patch.object(leadin, "_played", return_value=False):
            d, mins, _, then = leadin.pick(self.drills.__getitem__, "strafe", DAY, None)
        self.assertEqual((d["id"], mins, then), ("flow", 5, ["strafe", DAY, 34]))
        self.assertEqual(blocks.cut(d, mins, DAY), (5, None))  # the flow has no blocks
        self.assertEqual(self.cut(34), (17, [1, 2]))
        self.assertEqual(self.cut(17, "de_mirage"), (17, [2, 2]))
        self.assertEqual(self.cut(15), (15, None))

    def test_a_block_played_the_next_one_on_another_map_without_the_flow(self) -> None:
        a = {"drill": "strafe", "date": "2026-12-22", "for": DAY, "server": "s1", "map": "de_dust2", "block": [1, 3]}
        maps = ["de_mirage", "de_dust2", "de_inferno"]
        sd = replace(serverdrills.DRILLS["strafe"], maps=lambda ms: [m for m in ms if m in maps])
        with mock.patch.dict(serverdrills.DRILLS, {"strafe": sd}), \
                mock.patch.object(refill.catchup, "minutes", return_value=22), \
                mock.patch.object(refill.history, "cleared_maps", return_value=[]):
            got = refill.again(a, {"log": {"complete": False}}, self.drills.__getitem__)
        self.assertEqual(got, ["strafe", DAY, 22, ["de_dust2"]])
        with mock.patch.object(leadin.today, "slot", return_value=(22, DAY)):
            d, mins, _, then = leadin.pick(self.drills.__getitem__, *got[:3])  # type: ignore[index]
        self.assertEqual((d["id"], mins, then), ("strafe", 22, None))  # a part: no flow before it

    def test_a_short_block_counts_its_active_minutes(self) -> None:
        row = {"drill": "strafe", "for": DAY, "why": "partial", "minutes": 12,
               "evidence": {"countable": True, "verified": False, "active_min": 8}}
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "history.jsonl"
            p.write_text(json.dumps(row) + "\n")
            self.assertEqual(history.played(p), {DAY: {"strafe": 8}})
        self.assertEqual(date.fromisoformat(DAY).weekday(), self.drills["strafe"]["weekly"]["weekday"])


if __name__ == "__main__":
    unittest.main()
