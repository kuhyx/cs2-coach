"""coach.nadetest: the lineups drill's self-test, its staged spots and rows."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from coach import (
    nadebounce,
    nadefirstbounce,
    nadehelp,
    naderush,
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
            del ss[-1], odd_ss[-1]   # nadelift's
            mixed = ss[-3:-1]   # WrongAim.cs
            del ss[-3:-1], odd_ss[-3:-1]
            still = ss[-2]["label"]   # nadebad last
            taught = Path(opts["taught"]).read_text().splitlines()
            session = nd.session("de_dust2", opts["folder"], tries=opts["tries"], every=True, taught=opts["taught"])
            self.assertNotIn("taught_from", nd.session("de_dust2", opts["folder"], every=True))
        ss, copies, odd_ss = ss[:-4], ss[-4:-2], [*odd_ss[:-4], odd_ss[-2]]
        self.assertEqual(copies, nadetries.cap(nadetest.naderefind.stage(ss)))   # Refind.cs
        # standing throws, habits, smokes first (nadetest._replayable)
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
