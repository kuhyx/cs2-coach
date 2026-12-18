"""Peeks cleared with the day's minutes left: again on a map not cleared that day (kuhy, 2026-12-18:
"I still had like solid 70 minutes left ... practicing OTHER lost duels I had on OTHER MAPS")."""
from __future__ import annotations

import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from typing import ClassVar
from unittest import mock

from coach import history, launch, refill, serverdrills
from coach import practice as P

DAY = "2026-12-18"


def row(drill: str, mp: str, event: str | None, day: str = DAY, for_: str | None = None) -> dict:
    rows = [{"result": "won"}] + ([{"event": event}] if event else [])
    return {"drill": drill, "date": day, "for": for_, "map": mp, "rows": rows}


class ClearedMapsTest(unittest.TestCase):
    def test_only_that_days_sessions_that_cleared_every_spot(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "history.jsonl"
            rs = [row("peeks", "de_dust2", "complete"), row("peeks", "de_mirage", "timeup"),
                  row("peeks", "de_nuke", "complete", day="2026-12-17"), row("xhair", "de_inferno", "complete"),
                  row("peeks", "de_ancient", "complete", day="2026-12-17", for_=DAY), row("peeks", "de_anubis", None)]
            f.write_text("".join(json.dumps(r) + "\n" for r in rs))
            self.assertEqual(history.cleared_maps("peeks", DAY, f), ["de_ancient", "de_dust2"])
            self.assertEqual(history.cleared_maps("peeks", "2026-12-16", f), [])


class AgainTest(unittest.TestCase):
    MAPS: ClassVar[list[str]] = ["de_mirage", "de_dust2", "de_inferno"]
    A: ClassVar[dict] = {"drill": "peeks", "date": DAY, "for": None, "server": "s1", "map": "de_dust2"}
    EV: ClassVar[dict] = {"log": {"complete": True}}

    def again(self, a: dict = A, ev: dict = EV, item: dict | None = None, cleared: list[str] | None = None,
              maps: list[str] = MAPS) -> list | None:
        items = [{"drill": "dm", "drilled": False, "minutes": 30}] + \
            ([item if item is not None else {"drill": "peeks", "drilled": False, "minutes": 70}] if item != {} else [])
        with mock.patch.dict(serverdrills.DRILLS, {"peeks": replace(serverdrills.DRILLS["peeks"], maps=lambda ms: maps)}), \
                mock.patch.object(refill.plan, "today", return_value={"items": items}), \
                mock.patch.object(refill.history, "cleared_maps", return_value=["de_dust2"] if cleared is None else cleared):
            return refill.again(a, ev, lambda d: {"id": d, "launch": {"maps": self.MAPS}})

    def test_cleared_with_minutes_left_goes_on_with_the_rest_elsewhere(self) -> None:
        self.assertEqual(self.again(), ["peeks", None, 70, ["de_dust2"]])
        self.assertEqual(self.again(self.A | {"for": "2026-12-19"}), ["peeks", "2026-12-19", 70, ["de_dust2"]])

    def test_otherwise_the_next_drill(self) -> None:
        self.assertIsNone(self.again(ev={"log": {"complete": False}}))  # time up
        self.assertIsNone(self.again(ev={}))
        self.assertIsNone(self.again(self.A | {"server": None}))  # its console version
        self.assertIsNone(self.again(self.A | {"drill": "xhair"}))  # no refill
        self.assertIsNone(self.again(self.A | {"drill": "dm"}))  # not a server drill
        self.assertIsNone(self.again(item={"drill": "peeks", "drilled": True, "minutes": 0}))
        self.assertIsNone(self.again(item={"drill": "peeks", "drilled": False, "minutes": 0}))
        self.assertIsNone(self.again(item={}))  # not on that day's list
        self.assertIsNone(self.again(cleared=self.MAPS))  # every map cleared
        self.assertIsNone(self.again(maps=["de_dust2"]))  # the only map with duels

    def test_advance_starts_it_on_another_map(self) -> None:
        with mock.patch.object(P, "start") as start:
            P._advance(["peeks", None, 70, ["de_dust2"]])
        start.assert_called_once_with("peeks", None, 70, ["de_dust2"])


class TargetAvoidTest(unittest.TestCase):
    DRILL: ClassVar[dict] = {"id": "peeks", "launch": {"maps": ["de_mirage", "de_dust2"], "server": True}}

    def test_a_map_cleared_today_is_not_picked(self) -> None:
        with mock.patch.dict(serverdrills.DRILLS, {"peeks": replace(serverdrills.DRILLS["peeks"], maps=lambda ms: ms)}), \
                mock.patch.object(launch.peekserver, "usable", return_value=True), \
                mock.patch.object(launch, "cfg_ready", return_value=True), \
                mock.patch.object(launch, "_sessions_of", return_value=[]), \
                mock.patch.object(launch, "map_weights", return_value={}), \
                mock.patch.object(launch.peekserver, "password", return_value="p"):
            self.assertEqual(launch.target(self.DRILL)["map"], "de_mirage")
            self.assertEqual(launch.target(self.DRILL, avoid=["de_mirage"])["map"], "de_dust2")


class StartAvoidTest(unittest.TestCase):
    def test_start_passes_the_maps_to_avoid_to_the_target(self) -> None:
        seen: list = []
        with mock.patch.object(P, "one_start", mock.MagicMock()), \
                mock.patch.object(P, "_start", lambda *a: seen.append(a) or {}):
            P.start("peeks", None, 70, ["de_dust2"])
            P.start("peeks")
        self.assertEqual(seen, [("peeks", None, 70, ["de_dust2"]), ("peeks", None, None, [])])


class MoreMapsTest(unittest.TestCase):
    """Session opt "more_maps": lap 1 cleared ends "complete" (PeekReplay), the coach goes on elsewhere."""
    D: ClassVar[dict] = {"id": "peeks", "launch": {"maps": ["de_mirage", "de_dust2", "de_inferno"]}}

    def more(self, d: dict = D, mp: str = "de_dust2", cleared: tuple[str, ...] = ()) -> bool:
        with mock.patch.dict(serverdrills.DRILLS, {"peeks": replace(serverdrills.DRILLS["peeks"], maps=lambda ms: ms)}), \
                mock.patch.object(refill.history, "cleared_maps", return_value=list(cleared)):
            return refill.more(d, mp, DAY)

    def test_another_map_not_cleared_that_day(self) -> None:
        self.assertTrue(self.more())
        self.assertTrue(self.more(cleared=("de_mirage",)))
        self.assertFalse(self.more(cleared=("de_mirage", "de_inferno")))  # this map is the last one
        self.assertFalse(self.more(self.D | {"launch": {"maps": ["de_dust2"]}}))
        self.assertFalse(self.more(self.D | {"launch": None}))
        self.assertFalse(self.more(self.D | {"id": "xhair"}))  # no refill: its own way to end
        self.assertFalse(self.more(self.D | {"id": "dm"}))  # no server drill
        self.assertEqual(refill._left(self.D | {"id": "dm"}, DAY), [])

    def test_the_session_file_says_so(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "replay_de_dust2.json").write_text("[]")
            from coach import peekreplay
            self.assertTrue(peekreplay.session("de_dust2", folder=Path(d), more_maps=True)["more_maps"])
            self.assertNotIn("more_maps", peekreplay.session("de_dust2", folder=Path(d)))

    def test_start_tells_the_plugin(self) -> None:
        seen: list = []
        t = {"map": "de_dust2", "server": "peeks", "id": None, "mode": None, "modes": None, "exec": None, "cmd": None}
        d = {"id": "peeks", "minutes": 10}
        for more in (True, False):  # the second _load_active: busy, so no launch
            with mock.patch.object(P, "_load_active", side_effect=[None, {"drill": "dm"}]), \
                    mock.patch.object(P.leadin, "pick", return_value=(d, None, None, None)), \
                    mock.patch.object(P, "_target", lambda d, server=True, avoid=(): dict(t)), \
                    mock.patch.object(P.history, "resume", return_value={}), \
                    mock.patch.object(P.refill, "more", return_value=more), \
                    mock.patch.object(P.peekserver, "boot", lambda *a, **o: seen.append(o) or "sid"), \
                    self.assertRaises(P.PracticeError):
                P._start("peeks")
        self.assertEqual(seen, [{"more_maps": True}, {}])
