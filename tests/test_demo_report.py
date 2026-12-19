"""coach.report: weekly markdown from match reports and practice input logs."""
from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from coach import report as R


def m(i: int, **kw) -> dict:
    d = {"demo": f"m{i:02d}.dem", "map": "de_mirage", "adr": 70.0, "hs_pct": 40.0, "opening_win_pct": 50.0,
         "deaths_traded_pct": 30.0, "untraded_deaths_with_team": 2.0, "util_dmg_per_round": 3.0,
         "enemies_flashed_per_round": 0.2, "moving_first_shots_pct": None, "flagged_rounds": [],
         "death_places": {}}
    d.update(kw)
    return d


class HelpersTest(unittest.TestCase):
    def test_avg(self) -> None:
        self.assertEqual(R._avg([{"a": 1}, {"a": 2}, {"a": None}, {}], "a"), 1.5)
        self.assertIsNone(R._avg([{"a": None}], "a"))
        self.assertIsNone(R._avg([], "a"))

    def test_gap(self) -> None:
        self.assertAlmostEqual(R._gap(60.0, 80.0, True), 0.25)
        self.assertAlmostEqual(R._gap(30.0, 15.0, False), 1.0)
        self.assertLess(R._gap(90.0, 80.0, True), 0)


class BuildTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.matches = self.tmp / "matches"
        self.inputs = self.tmp / "inputs"
        self.matches.mkdir()
        for p in (mock.patch.object(R, "MATCHES", self.matches), mock.patch.object(R, "INPUT_REPORTS", self.inputs),
                  mock.patch.object(R, "REPORTS", self.tmp)):
            p.start()
            self.addCleanup(p.stop)

    def put(self, rows: list[dict]) -> None:
        for i, row in enumerate(rows):
            p = self.matches / f"{row['demo']}.json"
            p.write_text(json.dumps(row))
            os.utime(p, (1_000_000 + i, 1_000_000 + i))  # mtime order = match order

    def test_empty(self) -> None:
        out = R.build()
        self.assertIn("Matches analyzed: 0 (window: last 0); practice input logs: 0", out)
        self.assertNotIn("| ADR |", out)
        self.assertNotIn("Where you die most", out)
        self.assertTrue(out.endswith("\n"))

    def test_trends_weaknesses_rounds_and_places(self) -> None:
        prev = [m(i, adr=60.0, hs_pct=40.0, opening_win_pct=60.0) for i in range(10)]
        recent = [m(10 + i, adr=90.0, hs_pct=40.0, opening_win_pct=40.0) for i in range(10)]
        recent[-1]["flagged_rounds"] = [{"round": 7, "place": "Ramp", "why": "lost opening duel",
                                         "cmd": "demo_gototick 123"}]
        recent[-2]["flagged_rounds"] = [{"round": 2, "place": "Mid", "why": "died alone", "cmd": "demo_gototick 9",
                                         "kind": "alone", "leak": True},
                                        {"round": 3, "place": "A", "why": "flash held", "cmd": "demo_gototick 8",
                                         "kind": "utility", "leak": False},
                                        {"round": 4, "place": None, "why": "you forced", "cmd": "demo_gototick 5",
                                         "kind": "buy_alone", "leak": False},
                                        {"round": 5, "place": "Mid", "why": "died with $5000", "cmd": "demo_gototick 6",
                                         "kind": "save", "leak": True}]
        recent[-2]["leak"] = {"label": "Dying alone", "count": 4, "of": 9, "cue": "Check the radar."}
        recent[-3]["leak"] = {"label": "Dying on a lost round's save", "count": 3, "of": 9, "cue": "Save.",
                              "practice": "Say saving."}
        recent[-1]["death_places"] = {"Ramp": 3, "Jungle": 1}
        recent[-2]["death_places"] = {"Ramp": 2}
        self.put(prev + recent)
        out = R.build()
        self.assertIn("Matches analyzed: 20 (window: last 10)", out)
        self.assertIn("| ADR | 90.0 | 60.0 ▲ | 80.0 |", out)
        self.assertIn("| Opening duels won | 40.0 | 60.0 ▼ | 50.0 |", out)
        self.assertIn("| Headshot % | 40.0 | 40.0 = | 40.0 |", out)
        self.assertNotIn("First shots fired while moving", out)  # never measured: no row
        weak = out.split("## Top 3 weaknesses")[1].split("## Rounds to watch")[0]
        self.assertEqual(weak.count("- **"), 3)
        self.assertIn("- **Utility damage / round**: 3.0 vs target 6.0", weak)
        self.assertIn("- m19.dem (de_mirage) round 7 @ Ramp: lost opening duel — `demo_gototick 123`", out)
        self.assertIn("- m18.dem (de_mirage): your leak is **Dying alone**, 4 of 9: Check the radar.", out)
        self.assertIn("- m17.dem (de_mirage): your leak is **Dying on a lost round's save**, 3 of 9: Save. Practice: Say saving.", out)
        self.assertIn("- m18.dem (de_mirage) round 2 @ Mid [alone, the leak]: died alone — `demo_gototick 9`", out)
        self.assertIn("- m18.dem (de_mirage) round 4 [economy: buy_alone]: you forced — `demo_gototick 5`", out)
        self.assertIn("- m18.dem (de_mirage) round 5 @ Mid [economy: save, the leak]: died with $5000", out)
        self.assertIn("round 3 @ A [utility]: flash held", out)
        places = out.split("## Where you die most")[1]
        self.assertLess(places.index("de_mirage:Ramp: 5"), places.index("de_mirage:Jungle: 1"))

    def test_no_previous_window_and_practice_logs(self) -> None:
        good = {"adr": 99.0, "hs_pct": 60.0, "opening_win_pct": 70.0, "deaths_traded_pct": 60.0,
                "untraded_deaths_with_team": 0.0, "util_dmg_per_round": 9.0, "enemies_flashed_per_round": 1.0}
        self.put([m(0, **good)])
        self.inputs.mkdir()
        (self.inputs / "a.json").write_text(json.dumps({"moving_pct": 30.0, "counter_of_moving_stops_pct": None}))
        out = R.build()
        self.assertIn("practice input logs: 1", out)
        self.assertIn("| ADR | 99.0 | –  | 80.0 |", out)
        self.assertIn("| Practice: first shots with a move key held | 30.0 | – | 10.0 |", out)
        self.assertNotIn("Practice: stops done", out)
        weak = out.split("## Top 3 weaknesses")[1].split("## Rounds to watch")[0]
        self.assertEqual(weak.count("- **"), 1)  # targets met: only the practice gap is listed

    def test_main_writes_dated_file(self) -> None:
        self.put([m(0)])
        buf = io.StringIO()
        with redirect_stdout(buf):
            R.main()
        files = list(self.tmp.glob("weekly-*.md"))
        self.assertEqual(len(files), 1)
        self.assertEqual(buf.getvalue().strip(), str(files[0]))
        self.assertIn("Matches analyzed: 1", files[0].read_text())


if __name__ == "__main__":
    unittest.main()
