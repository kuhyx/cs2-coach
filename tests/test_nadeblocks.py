"""The lineup drills play a long day in one session per map: smokes on the one he is mastering, flashes and mollies on
each of theirs once (kuhy, 2027-01-01; blocks of 15 minutes before, which came back to the same map)."""
from __future__ import annotations

import unittest
from dataclasses import replace
from unittest import mock

from coach import blocks, drillplan, refill, serverdrills

KINDS = ("smokes", "flashes", "mollies")


class LineupBlocksTest(unittest.TestCase):
    def setUp(self) -> None:
        self.drills = {d["id"]: d for d in drillplan.read()["drills"]}

    def cut(self, drill: str, left: int, played: list[str], focus: str | None) -> tuple:
        sd = replace(serverdrills.DRILLS[drill], maps=lambda ms: ms)
        with mock.patch.dict(serverdrills.DRILLS, {drill: sd}), \
                mock.patch.object(blocks.nadefocus, "of", return_value=focus), \
                mock.patch.object(blocks.history, "played_maps", return_value=played):
            return blocks.cut(self.drills[drill], left, "2026-12-19")

    def test_smokes_stay_on_the_map_he_masters_in_one_session(self) -> None:
        self.assertEqual(self.cut("smokes", 90, [], "de_dust2"), (90, None))
        self.assertEqual(self.cut("smokes", 40, ["de_dust2"], "de_dust2"), (40, None))
        self.assertIn("A long day is one session.", self.drills["smokes"]["rules"])

    def test_the_others_are_one_session_per_map(self) -> None:
        for k in ("flashes", "mollies"):
            self.assertEqual(self.cut(k, 90, [], None), (30, [1, 3]), k)
            self.assertEqual(self.cut(k, 60, ["de_mirage"], None), (30, [2, 3]), k)
            self.assertIn("one session per map", self.drills[k]["rules"], k)

    def again(self, drill: str) -> list | None:
        a = {"drill": drill, "date": "2026-12-19", "for": None, "server": "s1", "map": "de_dust2", "block": [1, 4]}
        maps = ["de_mirage", "de_dust2", "de_inferno"]
        sd = replace(serverdrills.DRILLS[drill], maps=lambda ms: [m for m in ms if m in maps])
        with mock.patch.dict(serverdrills.DRILLS, {drill: sd}), \
                mock.patch.object(refill.catchup, "minutes", return_value=67) as left, \
                mock.patch.object(refill.nadefocus, "mastered", return_value=False), \
                mock.patch.object(refill.history, "cleared_maps", return_value=[]):
            got = refill.again(a, {"log": {"complete": False}}, self.drills.__getitem__)
        left.assert_called_once_with(drill, None)
        return got

    def test_a_block_played_the_next_one_on_another_map(self) -> None:
        self.assertEqual(self.again("flashes"), ["flashes", None, 67, ["de_dust2"]])

    def test_the_smokes_next_block_stays_on_the_map(self) -> None:
        """kuhy, 2026-12-28: one map until it is mastered (coach.nadefocus)."""
        self.assertEqual(self.again("smokes"), ["smokes", None, 67, []])


if __name__ == "__main__":
    unittest.main()
