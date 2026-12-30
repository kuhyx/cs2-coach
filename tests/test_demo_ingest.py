"""coach.ingest: collect demos, analyze the new ones, verdicts, notifications, input logs."""
from __future__ import annotations

import bz2
import io
import json
import os
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from coach import ingest as I

VERDICT = {"summary": "Mirage, 20-15: no big leak against the targets. Keep the drills going.", "good": [], "bad": []}


class Tmp(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.demos, self.matches = self.tmp / "demos", self.tmp / "reports" / "matches"
        self.inputs, self.input_reports = self.tmp / "inputs", self.tmp / "reports" / "inputs"
        for p in (mock.patch.object(I, "DEMOS", self.demos), mock.patch.object(I, "MATCHES", self.matches),
                  mock.patch.object(I, "INPUTS", self.inputs), mock.patch.object(I, "INPUT_REPORTS", self.input_reports),
                  mock.patch.object(I.subprocess, "run")):  # never a real notify-send
            self.run_mock = p.start()
            self.addCleanup(p.stop)


class CollectTest(Tmp):
    def test_sources(self) -> None:
        home, cs2 = self.tmp / "home", self.tmp / "cs2"
        (home / "Downloads").mkdir(parents=True)
        for f in ("a.dem", "b.dem.bz2", "notes.txt"):
            (home / "Downloads" / f).touch()
        csgo = cs2 / "game" / "csgo"
        for f in ("replays/m1.dem", "_test/t.dem", "m2.dem"):
            (csgo / f).parent.mkdir(parents=True, exist_ok=True)
            (csgo / f).touch()
        with mock.patch.object(Path, "home", return_value=home), mock.patch.object(I, "cs2_dir", return_value=cs2):
            self.assertEqual(sorted(p.name for p in I.sources()), ["a.dem", "b.dem.bz2", "m1.dem", "m2.dem"])
        with mock.patch.object(Path, "home", return_value=home), mock.patch.object(I, "cs2_dir", return_value=None):
            self.assertEqual(sorted(p.name for p in I.sources()), ["a.dem", "b.dem.bz2"])

    def test_collect_copies_and_unpacks_once(self) -> None:
        src = self.tmp / "src"
        src.mkdir()
        (src / "a.dem").write_bytes(b"plain")
        with bz2.open(src / "b.dem.bz2", "wb") as f:
            f.write(b"packed")
        with mock.patch.object(I, "sources", return_value=sorted(src.iterdir())):
            new = I.collect()
            self.assertEqual(new, [self.demos / "a.dem", self.demos / "b.dem"])
            self.assertEqual((self.demos / "a.dem").read_bytes(), b"plain")
            self.assertEqual((self.demos / "b.dem").read_bytes(), b"packed")
            self.assertEqual(I.collect(), [])  # already there


class ReportsTest(Tmp):
    def test_has_duels(self) -> None:
        f = self.tmp / "r.json"
        self.assertFalse(I._has_duels(f))  # missing
        f.write_text("{oops")
        self.assertFalse(I._has_duels(f))
        cases = [({}, False), ({"lost_duels": []}, True), ({"lost_duels": [{"trace": {}}]}, True),
                 ({"lost_duels": [{"killer": "7"}]}, True), ({"lost_duels": [{"me": {}}]}, False)]
        for report, want in cases:
            f.write_text(json.dumps(report))
            self.assertEqual(I._has_duels(f), want, report)

    def test_current_needs_throws_paths_and_guns(self) -> None:
        f = self.tmp / "c.json"
        self.assertFalse(I._current(f))  # missing
        full = {"lost_duels": [], "throws": [], "paths": [], "kill_weapons": {}, "trade_chances": [], "moving_at": []}
        cases = [(full, True), ({"lost_duels": []}, False), ({k: v for k, v in full.items() if k != "trade_chances"}, False), (full | {"lost_duels": [{"me": {}}]}, False),
                 ({k: v for k, v in full.items() if k != "paths"}, False),
                 ({k: v for k, v in full.items() if k != "moving_at"}, False),  # re-read for coach.matchmoving
                 (full | {"throws": [{"nade": "flashbang", "side": "T", "land": [0, 0, 0], "air_s": 1.0}]}, False),
                 (full | {"throws": [{"nade": "flashbang", "side": "T", "land": [0, 0, 0], "air_s": 1.0, "enemies": []}]}, True),
                 (full | {"trade_chances": [{"outcome": "missed"}]}, False), (full | {"trade_chances": [{"seen_s": None}]}, False),
                 (full | {"trade_chances": [{"seen_s": None, "busy": 0, "killer_dz": 4}]}, True),
                 (full | {"flagged_rounds": [{"kind": "utility"}]}, False),  # no in_hand: re-read for coach.roundout
                 (full | {"flagged_rounds": [{"kind": "utility", "in_hand": None}, {"kind": "trade"}, {"kind": "no_drop"}]}, True),
                 (full | {"lost_duels": [{"trace": {}}]}, False),  # no second enemy: re-read for coach.peekother
                 (full | {"lost_duels": [{"trace": {"other": None}}, {"killer": "1"}]}, True)]
        for report, want in cases:
            f.write_text(json.dumps(report))
            self.assertEqual(I._current(f), want, report)

    def test_add_verdicts(self) -> None:
        self.matches.mkdir(parents=True)
        (self.matches / "bad.json").write_text("not json")
        (self.matches / "new.json").write_text(json.dumps({"map": "de_mirage"}))
        (self.matches / "old.json").write_text(json.dumps({"map": "de_nuke", "verdict": "stale"}))
        with mock.patch.object(I.verdict, "verdict", return_value=VERDICT), mock.patch.object(I, "notify") as n:
            I.add_verdicts({"new"})
            n.assert_called_once_with(VERDICT)
            for name in ("new", "old"):
                self.assertEqual(json.loads((self.matches / f"{name}.json").read_text())["verdict"], VERDICT)
            os.utime(self.matches / "old.json", (1_000_000, 1_000_000))
            I.add_verdicts(set())
            n.assert_called_once()
        self.assertEqual((self.matches / "old.json").stat().st_mtime, 1_000_000)  # verdict current: not rewritten
        self.assertEqual((self.matches / "bad.json").read_text(), "not json")

    def test_notify(self) -> None:
        I.notify(VERDICT)
        args, kw = self.run_mock.call_args
        self.assertEqual(args[0][:5], ["notify-send", "-a", "cs2-coach", "-i", "applications-games"])
        self.assertEqual(args[0][5], "cs2-coach: Mirage, 20-15")
        self.assertTrue(args[0][6].startswith("no big leak"))
        self.assertEqual((kw["timeout"], kw["check"]), (5, False))
        for err in (OSError("no notify-send"), subprocess.TimeoutExpired("notify-send", 5)):
            self.run_mock.side_effect = err
            I.notify(VERDICT)  # swallowed


class MainTest(Tmp):
    def run_main(self, player: str | None = "765", setups: list | None = None, replays: list | None = None):
        def fake_analyze(demo: Path, sid: str) -> dict:
            if demo.stem == "broken":
                raise ValueError("bad demo")
            return {"demo": demo.name, "map": "de_mirage", "lost_duels": []}

        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(I, "collect") as collect, mock.patch.object(I, "steamid64", return_value=player), \
                mock.patch.object(I.analyze, "analyze", side_effect=fake_analyze) as an, \
                mock.patch.object(I, "add_verdicts") as av, \
                mock.patch.object(I.gamecredit, "settle", return_value={"credited": {"1": 33}}), \
                mock.patch.object(I.setups, "write", return_value=setups or []), \
                mock.patch.object(I.setups, "deploy", return_value="deployed") as deploy, \
                mock.patch.object(I.peekreplay, "write", return_value=replays or []), \
                mock.patch.object(I.xhairreplay, "write", return_value=[Path("/x/xhair_de_mirage.json")] if replays else []), \
                mock.patch.object(I.strafedrill, "write", return_value=[]), \
                mock.patch.object(I.spraydrill, "write", return_value=[]), \
                mock.patch.object(I.nadedrill, "write", return_value=[Path("/x/nades_de_mirage.json")] if replays else []), \
                mock.patch.object(I.timingsdrill, "write", return_value=[]), \
                mock.patch.object(I.utildrill, "write", return_value=[]), \
                mock.patch.object(I.tradedrill, "write", return_value=[]), \
                mock.patch.object(I.dmdrill, "write", return_value=[Path("/x/dm.json")] if replays else []), \
                mock.patch.object(I.inputs, "analyze_log", return_value={"moving_pct": 5.0}) as al, \
                redirect_stdout(out), redirect_stderr(err):
            I.main()
        collect.assert_called_once()
        return an, av, deploy, al, out.getvalue(), err.getvalue()

    def test_analyzes_new_and_outdated_demos(self) -> None:
        self.demos.mkdir()
        self.matches.mkdir(parents=True)
        for n in ("a", "broken", "done", "old"):
            (self.demos / f"{n}.dem").touch()
        (self.matches / "done.json").write_text(json.dumps({"lost_duels": [], "throws": [], "paths": [],
                                                             "kill_weapons": {}, "trade_chances": [],
                                                             "moving_at": []}))
        (self.matches / "old.json").write_text(json.dumps({"adr": 80}))  # before lost duels: again
        (self.matches / "nothrows.json").write_text(json.dumps({"lost_duels": []}))  # before throws: again
        (self.demos / "nothrows.dem").touch()
        an, av, deploy, al, out, err = self.run_main(setups=[Path("/x/de_mirage.cfg")], replays=[Path("/x/r.json")])
        self.assertEqual([c.args[0].stem for c in an.call_args_list], ["a", "broken", "nothrows", "old"])
        self.assertIn("analyzed a.dem", out)
        self.assertIn("FAILED broken.dem", out)
        self.assertIn("ValueError: bad demo", err)
        self.assertFalse((self.matches / "broken.json").exists())
        self.assertEqual(json.loads((self.matches / "old.json").read_text())["demo"], "old.dem")
        av.assert_called_once_with({"a"})  # a match read again is no news: no notification
        deploy.assert_called_once_with([Path("/x/de_mirage.cfg")])
        self.assertIn("peek setups: de_mirage.cfg -> deployed", out)
        self.assertIn("peek replays: r.json", out)
        self.assertIn("xhair spots: xhair_de_mirage.json", out)
        self.assertIn("nade spots: nades_de_mirage.json", out)
        self.assertIn("dm guns: dm.json", out)
        self.assertIn("game minutes: {'credited': {'1': 33}}", out)
        al.assert_not_called()  # no inputs dir
        self.assertTrue(self.input_reports.is_dir())

    def test_duplicates_are_the_shorter_names(self) -> None:
        names = ["match730_0038_08_411", "0038_08", "0039_09"]
        self.assertEqual(I.duplicates([Path(f"/d/{n}.dem") for n in names]), {"0038_08"})

    def test_a_match_twice_is_analyzed_once(self) -> None:
        self.demos.mkdir()
        self.matches.mkdir(parents=True)
        for n in ("match730_0038_08_411", "0038_08"):
            (self.demos / f"{n}.dem").touch()
        (self.matches / "0038_08.json").write_text("{}")
        an, *_ = self.run_main()
        self.assertEqual([c.args[0].stem for c in an.call_args_list], ["match730_0038_08_411"])
        self.assertFalse((self.matches / "0038_08.json").exists())

    def test_no_player_and_input_logs(self) -> None:
        self.demos.mkdir()
        (self.demos / "a.dem").touch()
        self.inputs.mkdir()
        (self.inputs / "s1.csv.gz").touch()
        (self.inputs / "s2.csv.gz").touch()
        self.input_reports.mkdir(parents=True)
        (self.input_reports / "s1.json").write_text('{"no_shot_clicks": 0}')
        (self.inputs / "s3.csv.gz").touch()
        (self.input_reports / "s3.json").write_text("{}")  # read while the log was still written
        os.utime(self.input_reports / "s3.json", (1, 1))
        for n, old in (("s4", "{}"), ("s5", "{")):  # before no-shooting drills' clicks were dropped; broken
            (self.inputs / f"{n}.csv.gz").touch()
            (self.input_reports / f"{n}.json").write_text(old)
            os.utime(self.input_reports / f"{n}.json", (2e9, 2e9))
        an, av, deploy, al, out, _ = self.run_main(player=None)
        an.assert_not_called()
        av.assert_called_once_with(set())
        deploy.assert_not_called()
        self.assertNotIn("peek", out)
        self.assertNotIn("xhair", out)
        self.assertEqual(al.call_args_list, [mock.call(self.inputs / f"s{i}.csv.gz") for i in (2, 3, 4, 5)])
        self.assertEqual(json.loads((self.input_reports / "s2.json").read_text()), {"moving_pct": 5.0})
        self.assertEqual(json.loads((self.input_reports / "s3.json").read_text()), {"moving_pct": 5.0})
        self.assertEqual((self.input_reports / "s1.json").read_text(), '{"no_shot_clicks": 0}')
        self.assertIn("analyzed input log s2.csv.gz", out)


if __name__ == "__main__":
    unittest.main()
