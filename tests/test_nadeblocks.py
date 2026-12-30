"""The lineup drills play a long day in blocks of at most 15 minutes (25 until kuhy, 2026-12-29), each its own session, on the next
map or the one he is mastering (review 1797683317: a 90-minute smokes session of a 20-minute drill crashed at 14 active minutes,
need_min 90, so it could never pass on time and the crash lost more)."""
from __future__ import annotations

import unittest
from dataclasses import replace
from unittest import mock

from coach import blocks, drillplan, refill, serverdrills

KINDS = ("smokes", "flashes", "mollies")


def plan(drill: str, full: int, left: int) -> dict:
    return {"items": [{"drill": drill, "full": full, "minutes": left, "drilled": False}]}


class LineupBlocksTest(unittest.TestCase):
    def setUp(self) -> None:
        self.drills = {d["id"]: d for d in drillplan.read()["drills"]}

    def test_each_kind_has_blocks_of_15(self) -> None:
        for k in KINDS:
            self.assertEqual(self.drills[k]["block"], 15, k)
            self.assertIn("blocks of up to 15 minutes", self.drills[k]["rules"], k)

    def test_a_90_minute_day_is_six_blocks_a_short_day_one(self) -> None:
        d = self.drills["smokes"]
        cases = {(90, 90): (15, [1, 6]), (90, 67): (14, [2, 6]), (90, 22): (11, [5, 6]),
                 (50, 50): (13, [1, 4]), (20, 20): (10, [1, 2]), (15, 15): (15, None)}
        for (full, left), want in cases.items():
            with mock.patch.object(blocks.plan, "today", return_value=plan("smokes", full, left)):
                self.assertEqual(blocks.cut(d, left, "2026-12-19"), want, (full, left))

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
