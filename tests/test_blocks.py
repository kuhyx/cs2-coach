"""A long day of one drill: one session per map, never the same map twice (kuhy, 2027-01-01); blocks of at most 15
minutes only with maps to spare."""
from __future__ import annotations

import contextlib
import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from typing import ClassVar
from unittest import mock

import test_practice_peeks  # its fixtures; a module import, so its tests are not collected twice here

from coach import blocks, refill, serverdrills
from coach import practice as P

PEEKS = {"id": "peeks", "minutes": 10, "block": 15}
TRADE = PEEKS | {"id": "trade"}


def items(full: int = 80, left: int = 80, drilled: bool = False) -> dict:
    return {"items": [{"drill": "peeks", "full": full, "minutes": left, "drilled": drilled}]}


class CutTest(unittest.TestCase):
    """kuhy, 2027-01-01: ""n" minutes on map "m" and with drill "z" in total it should not artificially split it"."""

    DAY = "2027-01-02"

    def ctx(self, maps: list[str], played: list[str]) -> contextlib.ExitStack:
        st = contextlib.ExitStack()
        st.enter_context(mock.patch.object(blocks, "maps", return_value=maps))
        st.enter_context(mock.patch.object(blocks.history, "played_maps", return_value=played))
        return st

    def cut(self, minutes: int, maps: str = "", played: str = "", d: dict = PEEKS) -> tuple:
        with self.ctx(maps.split(), played.split()):
            return blocks.cut(d, minutes, self.DAY)

    def test_one_map_is_one_session(self) -> None:
        self.assertEqual(self.cut(65, "a"), (65, None))
        self.assertEqual(self.cut(18, "a", "a"), (18, None))  # the day under way on it
        self.assertEqual(self.cut(80), (80, None))  # a Workshop course

    def test_one_session_per_map_never_a_map_twice(self) -> None:
        self.assertEqual(self.cut(80, "a b"), (40, [1, 2]))
        self.assertEqual(self.cut(40, "a b", "a"), (40, [2, 2]))
        self.assertEqual(self.cut(45, "a b", "a"), (45, [2, 2]))  # the first came short
        self.assertEqual(self.cut(9, "a b", "a b"), (9, None))

    def test_15_minutes_at_most_with_maps_to_spare(self) -> None:
        self.assertEqual(self.cut(25, "a b c d", d=TRADE), (13, [1, 2]))
        self.assertEqual(self.cut(15, "a b c d", d=TRADE), (15, None))
        self.assertEqual(self.cut(20, "a b c d", d=TRADE | {"block": 10}), (10, [1, 2]))

    def test_peeks_split_the_day_evenly_over_every_map(self) -> None:
        self.assertEqual(self.cut(123, "a b"), (62, [1, 2]))
        self.assertEqual(self.cut(100, "a b c d e"), (20, [1, 5]))
        self.assertEqual(self.cut(16, "a b"), (16, None))  # never 8 minutes a map

    def test_the_maps_not_started_on(self) -> None:
        for maps, played, but, want in (("a b c", "a", None, ["a"]), ("a b c", "a", ["b"], ["a", "b"]),
                                        ("a b", "a b", ["b"], ["b"]), ("a", "a", None, []), ("", "", None, [])):
            with self.ctx(maps.split(), played.split()):
                self.assertEqual(blocks.avoid(PEEKS, self.DAY, but), want, (maps, played, but))

    def test_the_maps_a_drill_goes_round(self) -> None:
        sd = replace(serverdrills.DRILLS["peeks"], maps=lambda ms: ms[:2])
        d = {"id": "peeks", "launch": {"maps": ["a", "b", "c"]}}
        with mock.patch.dict(serverdrills.DRILLS, {"peeks": sd}):
            self.assertEqual(blocks.maps(d), ["a", "b"])
            with mock.patch.object(blocks.nadefocus, "of", return_value="b"):
                self.assertEqual(blocks.maps(d), ["b"])
        self.assertEqual(blocks.maps({"id": "dm"}), [])

    def test_the_maps_played_that_day(self) -> None:
        def row(mp: str, ok: bool, **k: str) -> dict:
            return {"drill": "peeks", "date": self.DAY, "map": mp, "evidence": {"verified": ok}} | k
        rows = [row("b", True), row("a", True, date="2027-01-01", **{"for": self.DAY}), row("c", False),
                row("d", True, drill="trade"), row("e", True, **{"for": "2027-01-03"}), row("f", True) | {"evidence": None}]
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "history.jsonl"
            p.write_text("".join(json.dumps(r) + "\n" for r in rows))
            self.assertEqual(blocks.history.played_maps("peeks", self.DAY, p), ["a", "b"])


class NextBlockTest(unittest.TestCase):
    MAPS: ClassVar[list[str]] = ["de_mirage", "de_dust2", "de_inferno"]
    A: ClassVar[dict] = {"drill": "peeks", "date": "2026-12-18", "for": None, "server": "s1", "map": "de_dust2",
                         "block": [1, 4]}

    def again(self, a: dict = A, left: int = 60, drilled: bool = False, maps: list[str] = MAPS,
              cleared: list[str] | None = None) -> list | None:
        with mock.patch.dict(serverdrills.DRILLS, {"peeks": replace(serverdrills.DRILLS["peeks"], maps=lambda ms: maps)}), \
                mock.patch.object(refill.catchup, "minutes", return_value=0 if drilled else left), \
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
        for p in [mock.patch.object(P.today, "minutes_for", return_value=30),
                  mock.patch.object(P.today, "today", return_value=items(30, 30)),
                  mock.patch.object(blocks, "maps", return_value=["de_dust2", "de_mirage"]),
                  mock.patch.object(blocks.history, "played_maps", return_value=[])]:
            p.start()
            self.addCleanup(p.stop)

    def test_the_first_of_two_maps_then_the_next(self) -> None:
        self.session("peeks", "de_dust2", "casual", 15.5, 3)
        a = P._load_active()
        self.assertEqual((a["minutes"], a["block"]), (15, [1, 2]))
        self.assertEqual(P.live()["block"], [1, 2])  # type: ignore[index]
        self.results(12)  # the plugin's reps
        with mock.patch.object(P.today, "minutes_for", return_value=15):
            after = P._tick()  # its 15 minutes played: logged, the next block
        self.assertEqual(after[:3], ["peeks", None, 15])  # type: ignore[index]
        self.assertIsNone(P._load_active())
