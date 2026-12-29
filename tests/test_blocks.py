"""A long day of one drill in blocks of at most 15 minutes, or a smaller "block", each its own session
(review 1797596495: 80 minutes of peeks, a 10-minute drill; he stopped at 11 and it could not pass)."""
from __future__ import annotations

import unittest
from dataclasses import replace
from datetime import date
from typing import ClassVar
from unittest import mock

import test_practice_peeks  # its fixtures; a module import, so its tests are not collected twice here

from coach import blocks, refill, serverdrills
from coach import practice as P

PEEKS = {"id": "peeks", "minutes": 10, "block": 15}


def items(full: int = 80, left: int = 80, drilled: bool = False) -> dict:
    return {"items": [{"drill": "peeks", "full": full, "minutes": left, "drilled": drilled}]}


class CutTest(unittest.TestCase):
    def cut(self, minutes: int, full: int | None = 80, ahead: str | None = None, d: dict = PEEKS) -> tuple:
        plan = items(full) if full is not None else {"items": [{"drill": "dm", "full": 90}]}
        with mock.patch.object(blocks.plan, "today", return_value=plan) as today, \
                mock.patch.object(blocks.leadin, "verified_min", return_value=0):
            got = blocks.cut(d, minutes, ahead)
        if minutes > 0:
            today.assert_called_once_with(date.fromisoformat(ahead) if ahead else date.today())
        return got

    def test_the_day_in_even_blocks_of_at_most_its_block(self) -> None:
        self.assertEqual(self.cut(80), (14, [1, 6]))
        self.assertEqual(self.cut(69, ahead="2026-12-19"), (14, [2, 6]))  # 14, 14, 14, 14, 13
        self.assertEqual(self.cut(51), (13, [3, 6]))
        self.assertEqual(self.cut(13), (13, [6, 6]))  # the last block says so too
        self.assertEqual(self.cut(25, full=25), (13, [1, 2]))

    def test_one_block_is_no_block(self) -> None:
        self.assertEqual(self.cut(15, full=15), (15, None))
        self.assertEqual(self.cut(10, full=None), (10, None))  # not on that day's list: its own minutes
        self.assertEqual(self.cut(30, full=None), (15, [1, 2]))

    def test_a_drill_without_a_block_is_cut_too(self) -> None:
        self.assertEqual(self.cut(80, d={"id": "dm", "minutes": 90}, full=None), (14, [1, 6]))
        self.assertEqual(self.cut(0), (0, None))


class NextBlockTest(unittest.TestCase):
    MAPS: ClassVar[list[str]] = ["de_mirage", "de_dust2", "de_inferno"]
    A: ClassVar[dict] = {"drill": "peeks", "date": "2026-12-18", "for": None, "server": "s1", "map": "de_dust2",
                         "block": [1, 4]}

    def again(self, a: dict = A, left: int = 60, drilled: bool = False, maps: list[str] = MAPS,
              cleared: list[str] | None = None) -> list | None:
        with mock.patch.dict(serverdrills.DRILLS, {"peeks": replace(serverdrills.DRILLS["peeks"], maps=lambda ms: maps)}), \
                mock.patch.object(refill.plan, "today", return_value=items(80, left, drilled)), \
                mock.patch.object(refill.history, "cleared_maps", return_value=cleared or []):
            return refill.again(a, {"log": {"complete": False}}, lambda d: {"id": d, "launch": {"maps": self.MAPS}})

    def test_time_up_with_minutes_left_the_next_block_on_another_map(self) -> None:
        self.assertEqual(self.again(), ["peeks", None, 60, ["de_dust2"]])
        self.assertEqual(self.again(cleared=["de_inferno"]), ["peeks", None, 60, ["de_inferno", "de_dust2"]])
        self.assertEqual(self.again(self.A | {"for": "2026-12-19"}), ["peeks", "2026-12-19", 60, ["de_dust2"]])

    def test_the_only_map_left_is_played_again(self) -> None:
        self.assertEqual(self.again(maps=["de_dust2"]), ["peeks", None, 60, []])
        self.assertEqual(self.again(self.A | {"map": None}), ["peeks", None, 60, []])

    def test_the_day_played_is_the_end(self) -> None:
        self.assertIsNone(self.again(left=0))
        self.assertIsNone(self.again(drilled=True))
        self.assertIsNone(self.again(self.A | {"block": None}))  # no block: the next drill


class BlockSessionTest(unittest.TestCase):
    """practice: a peeks session is one block, the live object says which."""

    SERVER_T = test_practice_peeks.ReplayPeeksTest.SERVER_T
    CONSOLE_T = test_practice_peeks.ReplayPeeksTest.CONSOLE_T
    session = test_practice_peeks.ReplayPeeksTest.session
    results = test_practice_peeks.ReplayPeeksTest.results

    def setUp(self) -> None:
        test_practice_peeks.ReplayPeeksTest.setUp(self)  # type: ignore[arg-type]  (its fixtures, not its tests)
        for p in [mock.patch.object(P.today, "minutes_for", return_value=80),
                  mock.patch.object(P.today, "today", return_value=items())]:
            p.start()
            self.addCleanup(p.stop)

    def test_the_first_of_six_blocks_then_the_next(self) -> None:
        self.session("peeks", "de_dust2", "casual", 14.5, 3)
        a = P._load_active()
        self.assertEqual((a["minutes"], a["block"]), (14, [1, 6]))
        self.assertEqual(P.live()["block"], [1, 6])  # type: ignore[index]
        self.results(12)  # the plugin's reps
        with mock.patch.object(P.today, "today", return_value=items(left=60)):
            after = P._tick()  # its 14 minutes played: logged, the next block
        self.assertEqual(after[:3], ["peeks", None, 60])  # type: ignore[index]
        self.assertIsNone(P._load_active())
