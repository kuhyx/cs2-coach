"""coach.nadetest.test_checks: the lineups drill's checks on its rows."""
from __future__ import annotations

import unittest
from unittest import mock

from coach import (
    nadeaim,
    nadebias,
    nadebounce,
    nadefirstbounce,
    nadehelp,
    nadeidle,
    naderetest,
    naderush,
    nadeselfflash,
    nadeswitch,
    nadetest,
)


class Checks(unittest.TestCase):
    # mocked: each tested in tests/test_<module>.py
    @mock.patch.object(nadetest.nadeheld, "checks", return_value=[])
    @mock.patch.object(nadetest.nadewrongcall, "checks", return_value=[])
    @mock.patch.object(nadetest.nadestand, "checks", return_value=[])
    @mock.patch.object(nadeswitch, "checks", return_value=[])
    @mock.patch.object(naderush, "checks", return_value=[])
    @mock.patch.object(nadetest.nadecam, "checks", return_value=[])
    @mock.patch.object(nadetest.nadelearnvoid, "checks", return_value=[])
    @mock.patch.object(nadetest.nadeproven, "checks", return_value=[])
    @mock.patch.object(nadetest.nadeownpic, "checks", return_value=[])
    @mock.patch.object(nadetest.nadecomeback, "checks", return_value=[])
    @mock.patch.object(nadetest.nadevz, "checks", return_value=[])
    @mock.patch.object(nadeaim, "checks", return_value=[])
    @mock.patch("coach.nadebad.checks", return_value=[])
    @mock.patch("coach.nadelift.checks", return_value=[])
    @mock.patch("coach.nadeweak.checks", return_value=[])
    @mock.patch("coach.nadeturn.checks", return_value=[])
    @mock.patch("coach.nadenudge.checks", return_value=[])
    @mock.patch("coach.naderefind.checks", lambda _: [])
    @mock.patch("coach.nadestartoff.checks", lambda _: [])
    @mock.patch("coach.nadefocus.checks", lambda _: [])
    @mock.patch.object(nadehelp, "checks", return_value=[])
    @mock.patch.object(nadebias, "checks", return_value=[])
    @mock.patch.object(naderetest, "checks", return_value=[])
    @mock.patch.object(nadebounce, "checks", return_value=[])
    @mock.patch.object(nadefirstbounce, "checks", return_value=[])
    @mock.patch.object(nadeidle, "checks", return_value=[])
    @mock.patch.object(nadeselfflash, "checks", return_value=[])
    @mock.patch.object(nadetest, "moving_checks", return_value=[])   # tests/test_nadefresh.py
    @mock.patch.object(nadetest.nadepicture, "checks", return_value=[])
    @mock.patch.object(nadetest, "release_checks", return_value=[])   # tests/test_nadesuspect.py
    @mock.patch.object(nadetest.nademarks, "checks", return_value=[])
    def test_checks(self, *_: mock.Mock) -> None:
        rel = {"t": 100.0, "release_t": 98.5, "leftover_smoke": 0}   # the release 1.5 s before the burst; the clear left none
        def row(label: str, level: str, landed: bool, passed: bool = False, **k: object) -> dict:
            return {"spot": 5, "label": label, "stage": "aim", "landed": landed, "first": level == "blind",
                    "land": [1, 2, 3], "view": level, "level": level, "passed": passed, **rel} | k
        good = [{"spot": 1, "label": "A", "stage": "aim", "result": "landed", "landed": True, "first": True, "land": [1, 2, 3],
                 "level": "blind", "passed": False, "view": "blind", "recall": True, **rel},   # the recall spot first
                {"spot": 2, "label": "B", "stage": "aim", "result": "missed", "landed": False, "first": True, "how": "stuck",
                 "land": None, "view": "blind", "level": "blind", "passed": False, "t": 90.0, "release_t": None, "leftover_smoke": 0},
                {"spot": 2, "label": "B", "stage": "aim", "result": "missed", "landed": False, "first": False, "land": [1, 2, 3],
                 "view": "hints", "level": "hints", "passed": False, **rel},
                {"spot": 3, "label": "A" + nadetest.NEVER, "landed": True, "first": True, "shown": True, "view": "learn",
                 "stage": "learn", "land": [1, 2, 3], "level": "blind", "passed": False, "drift": [nadetest.DRIFT, 0.0], **rel}]
        # up the ladder: a blind miss, 2 marks, 2 marks for 3 s, a blind test of 2
        climb = [row("C", "blind", False), *[row("C", lv, True) for lv in ("hints", "hints", "fade", "fade", "test")],
                 row("C", "test", True, True)]
        skip = [row("D", "blind", False), *[row("D", "hints", False)] * 3]   # 3 misses in a row at hints
        good += climb + skip + [row("C", "retest", True, view="blind", retest=True)]   # C's retest: no part of its ladder
        pro = {"retest": False, "first": True, "promoted": True, "retest_why": "lap", "passed": False, "shown": False}   # nadepromote
        lap = [{"event": "lap", "n": 1}, {**row("C", "retest", True, view="blind"), **pro, "stage": "aim"},
               {"event": "lap", "n": 1}, {**row("C", "retest", True, view="call"), **pro, "stage": "call"}]   # nadespare, last
        good[0] |= {"paused_s": 0.5, "secs": 0.22, "foreign_bursts": 1}   # the scoreboard a moment: it went on; a stray burst
        good[2] |= {"paused_s": 4.6, "secs": 0.71}   # idle past RESTART_S: the throw again
        self.assertTrue(all(ok for _, ok in nadetest.test_checks([*good, *lap])))
        self.assertFalse(any(ok for _, ok in nadetest.test_checks([])))
        unhelped = [*good[:2], {**good[2], "view": "blind"}, *good[3:], *lap]   # stuck, yet the next try no more help
        self.assertEqual([ok for _, ok in nadetest.test_checks(unhelped)], [True] * 3 + [False] + [True] * 16)
        learn = {**good[3], "spot": 4, "label": "A" + nadetest.LEARN}
        self.assertTrue(all(ok for _, ok in nadetest.test_checks([*good, learn, *lap])))
        counted = {**learn, "shown": False, "view": "blind"}   # a learn spot's first throw counted
        self.assertFalse(nadetest.test_checks([*good, counted])[4][1])
        kept = {**good[3], "stage": "aim", "shown": False, "view": "blind"}   # Taught.Check left it at aim
        self.assertFalse(nadetest.test_checks([*good[:3], kept])[5][1])
        demoted = {**good[0], "stage": "learn"}   # a spot he landed before went back too
        self.assertFalse(nadetest.test_checks([demoted, *good[1:]])[5][1])
        self.assertFalse(nadetest.test_checks([*good[:3], *good[4:]])[5][1])   # no never-landed spot thrown
        self.assertFalse(nadetest.test_checks([*good, {**good[0], "label": "E", "level": None}])[6][1])   # no level
        self.assertFalse(nadetest.test_checks([{k: v for k, v in r.items() if k != "passed"} for r in good])[6][1])
        self.assertFalse(nadetest.test_checks([*good[:4], *skip])[7][1])   # no spot climbed
        self.assertFalse(nadetest.test_checks([*good[:4], *climb[:-1], *skip])[7][1])   # climbed, never passed
        self.assertFalse(nadetest.test_checks([*good[:4], *climb])[8][1])   # no spot moved on after 3 misses
        self.assertFalse(nadetest.test_checks([*good[:4], *climb, *skip[:-1], row("D", "hints", True)])[8][1])
        self.assertFalse(nadetest.test_checks([*good[:4], *climb, *skip[:-1], row("D", "fade", False)])[8][1])
        ceiling = [row("D", "blind", False), *[row("D", "hints", False)] * (nadetest.TRIES - 1)]   # the ceiling, not the run
        self.assertFalse(nadetest.test_checks([*good[:4], *climb, *ceiling])[8][1])
        for bad in ({**good[0], "release_t": None}, {**good[0], "release_t": 101.0}):   # none, or after the burst
            self.assertFalse(nadetest.test_checks([bad, *good[1:]])[9][1])
        self.assertFalse(nadetest.test_checks([good[0], {**good[1], "release_t": 89.0}, *good[2:]])[9][1])   # stuck: none
        self.assertFalse(nadetest.test_checks([{**good[0], "secs": 0.52}, *good[1:]])[10][1])   # the pause stayed in secs
        self.assertFalse(nadetest.test_checks([{**good[0], "paused_s": None}, *good[1:]])[10][1])
        self.assertFalse(nadetest.test_checks([*good[:2], {**good[2], "secs": 11.6}, *good[3:]])[11][1])   # not started again
        self.assertFalse(nadetest.test_checks([*good[:2], {**good[2], "paused_s": nadetest.RESTART_S - 1}, *good[3:]])[11][1])
        self.assertFalse(nadetest.test_checks([{**good[0], "foreign_bursts": 0}, *good[1:]])[12][1])   # none ignored
        self.assertFalse(nadetest.test_checks([{**good[0], "how": "burst"}, *good[1:]])[12][1])   # the stray was taken
        self.assertFalse(nadetest.test_checks([*good[:3], {**good[3], "leftover_smoke": 1}, *good[4:]])[13][1])
        self.assertFalse(nadetest.test_checks([{k: v for k, v in r.items() if k != "leftover_smoke"} for r in good])[13][1])
        # drift: on the exact angles the bot's view moved DRIFT down; a throw he aimed himself has none
        self.assertFalse(nadetest.test_checks([*good[:3], {**good[3], "drift": None}, *good[4:]])[14][1])
        self.assertFalse(nadetest.test_checks([*good[:3], {**good[3], "drift": [0.0, 0.0]}, *good[4:]])[14][1])
        self.assertFalse(nadetest.test_checks([{**good[0], "drift": [0.0, 0.0]}, *good[1:]])[14][1])
        self.assertTrue(nadetest.test_checks([*good[:2], {**good[2], "drift": [0.3, 0.0]}, *good[3:]])[14][1])   # put back at hints
        self.assertFalse(nadetest.test_checks([*good[:3], *good[4:]])[14][1])   # no throw from the exact angles
