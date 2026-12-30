"""coach.nadetest: the lineups drill's self-test, its staged spots and rows, and its checks."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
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
    nadetries,
)
from coach import nadedrill as nd
from tests.test_drill_nadedmtimings import GOOD, THROWS, lineup, throw


class SelfTest(unittest.TestCase):
    def test_stage(self) -> None:
        run = {**throw(land=(900.0, 0.0, 0.0)), "vel": [200.0, 0.0, 0.0]}
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(nd, "spot_file", side_effect=lambda mp, folder=Path(tmp) / "none": folder / f"n_{mp}.json"), \
                mock.patch.object(nd.setups, "load_matches", return_value=[{"map": "de_dust2", "throws": [run, *THROWS]}]), \
                mock.patch.object(nd.gamelog, "LINEUPS", Path(tmp) / "l.json"), \
                mock.patch.object(nd, "BOOK", Path(tmp)):
            run = {**lineup(name="Run smoke"), "move": "running_one_step"}   # a book running throw: not replayed
            both = {**lineup(how="throw", name="Lob smoke"), "click": "both"}   # nor a weaker throw
            (Path(tmp) / "de_dust2-01.json").write_text(json.dumps([run, both, *GOOD["de_dust2"]]))
            opts = nadetest.test_stage(Path(tmp), 4)
            (Path(tmp) / "odd").mkdir()
            odd = nadetest.test_stage(Path(tmp) / "odd", 3)
            odd_ss = json.loads((odd["folder"] / "n_de_dust2.json").read_text())
            ss = json.loads((opts["folder"] / "n_de_dust2.json").read_text())
            mixed = ss[-3:-1]   # WrongAim.cs
            del ss[-3:-1], odd_ss[-3:-1]
            still = ss[-2]["label"]   # nadebad last
            taught = Path(opts["taught"]).read_text().splitlines()
            session = nd.session("de_dust2", opts["folder"], tries=opts["tries"], every=True, taught=opts["taught"])
            self.assertNotIn("taught_from", nd.session("de_dust2", opts["folder"], every=True))
        ss, copies, odd_ss = ss[:-4], ss[-4:-2], [*odd_ss[:-4], odd_ss[-2]]
        self.assertEqual(copies, nadetries.cap(nadetest.naderefind.stage(ss)))   # Refind.cs
        # standing throws first (a jumpthrow, a weaker or a running one after), his habits (a
        # target near the formula's throw) before the book's (cs2util's real burst), smokes first
        self.assertEqual([(s["source"], s["nade"], s["count"], s.get("how")) for s in ss],
                         [("demo", "smokegrenade", 3, None), ("demo", "smokegrenade", 3, "jumpthrow"), ("demo", "smokegrenade", 3, None),
                          ("demo", "molotov", 3, None),
                          ("demo", "molotov", 3, None), ("book", "smokegrenade", 0, "throw"),
                          *[("demo", "smokegrenade", 3, None)] * 6, ("demo", "smokegrenade", 3, "jumpthrow"), *[("demo", "smokegrenade", 3, None)] * 3])
        # the first again to learn (n even), and again at "aim" with no landed row: Taught.Check's
        # the second the first again at "aim" to climb the ladder (only a habit's exact throw lands)
        self.assertEqual([s.get("stage") for s in ss], [None, "aim", *[None] * 4, "learn", "aim", *[None] * 5, "aim", None, "call"])
        self.assertEqual(ss[1]["label"], ss[0]["label"] + nadetest.CLIMB)
        self.assertEqual(ss[1]["click"], "left")   # the bot right-clicks it (Release.cs)
        self.assertEqual(ss[1]["vz_ok"], nadetest.nadevz.TEST_OK)   # his landed range: the bot jumps faster (coach.nadevz)
        # the last of the n spots target_suspect (2+), no other
        self.assertEqual([i for i, s in enumerate(ss) if s.get("target_suspect")], [5])
        self.assertTrue(ss[5]["label"].endswith(nadetest.SUSPECT) and odd_ss[4]["label"].endswith(nadetest.SUSPECT))
        # the third the first's throw, its own target 2000 u off, in a set with the first (no target: its burst)
        self.assertEqual((ss[2]["label"], ss[2]["land"][0] - ss[0]["land"][0], ss[2]["land"][1:]),
                         (ss[0]["label"] + nadetest.WRONG, 2000, ss[0]["land"][1:]))
        self.assertEqual(ss[2]["set"]["siblings"], [{"label": ss[0]["label"], "call": ss[0]["label"].upper(), "land": None}])
        self.assertEqual(ss[2]["ways"], [1, 2])
        self.assertEqual(ss[2]["technique"], "standing throws, 1/3 at call")
        self.assertTrue(ss[-10]["label"].endswith(nadetest.LEARN) and ss[-9]["label"].endswith(nadetest.NEVER))
        self.assertEqual((ss[-8]["label"], ss[-8]["move"]), (ss[0]["label"] + nadetest.MOVED, "running_one_step"))
        base = {k: v for k, v in ss[0].items() if k not in ("recall", "recall_n")}   # a recall spot, no copy
        self.assertEqual((ss[0]["recall_n"], [s for s in ss if s.get("recall")]), ([1, 1], ss[:1]))
        self.assertEqual(ss[-7], nadetries.cap([nadehelp.stage(base)])[0])   # a near miss (Help.cs)
        self.assertEqual(ss[-6], nadefirstbounce.stage(nadebounce.stage(base)))   # thrown at the floor (Bounce.cs)
        self.assertEqual(ss[-4], nadetries.cap([nadetest.nadeheld.stage(base)])[0])   # Held.cs
        self.assertEqual(ss[-3], nadetries.cap([nadetest.nadewrongcall.stage(base)])[0])
        self.assertEqual(ss[-2], nadeswitch.stage(base, []))
        self.assertEqual(ss[-1], nadetries.cap([nadetest.nadenudge.stage(base)])[0])   # CallNudge.cs
        self.assertEqual([s.get("stage") for s in odd_ss], [None, "aim", *[None] * 3, "aim", *[None] * 5, "aim", None, "call", "learn"])   # n odd
        self.assertEqual((opts["tries"], opts["every"], opts["stuck"]), (nadetest.TRIES, True, 3.0))
        self.assertEqual(ss[-5]["tries"], nadetries.TRIES[naderush.RUSH])   # coach.nadetries
        self.assertEqual(session["taught_from"], opts["taught"])
        rows = [json.loads(x) for x in taught[:-2]]
        self.assertEqual(taught[-2:], ["{", "[1]"])   # Taught.Landed skips them
        landed = {r["label"] for r in rows if r["landed"] and r["map"] == "de_dust2"}
        self.assertTrue(still.endswith(nadetest.nadestill.STILL))
        self.assertEqual(landed, {still, *(s["label"] for s in ss[:-9] + ss[-7:] + copies + mixed)})   # no NEVER, MOVED
        self.assertEqual({r["map"] for r in rows if r["label"] == ss[-9]["label"]}, {"de_dust2", "de_other"})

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
    @mock.patch("coach.nadeweak.checks", return_value=[])
    @mock.patch("coach.nadeturn.checks", return_value=[])
    @mock.patch("coach.nadenudge.checks", return_value=[])
    @mock.patch("coach.naderefind.checks", lambda _: [])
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
