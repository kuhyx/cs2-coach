"""Trade drill: a spot traded at full speed starts there (coach.tradefast, Model.Fast.cs)."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from coach import history
from coach import tradeband as B
from coach import tradedrill as T
from coach import tradefast as F
from coach import tradestage as S
from coach.paths import ROOT

ME, KILLER = [1.0, 2.0, 3.0], [4.0, 5.0, 6.0]
SPOT = {"label": "A", "me": {"pos": ME, "weapon": "weapon_ak47"}, "killer": {"pos": KILLER}}


def rep(traded: bool, **kw: object) -> dict:
    return {"map": "de_dust2", "label": "A", "me": ME, "killer": KILLER, "spot": 1, "stage": 1,
            "result": "traded" if traded else "lost", "traded": traded} | kw


def trade(*rows: dict) -> dict:
    return {"drill": "trade", "rows": list(rows)}


def marked(*sessions: dict) -> int | None:
    return F.mark("de_dust2", [SPOT], list(sessions))[0].get("stage0")


class FastTest(unittest.TestCase):
    def test_two_of_the_last_three_full_speed_reps_over_sessions(self) -> None:
        self.assertEqual(marked(trade(rep(True)), trade(rep(False), rep(True))), 1)
        self.assertIsNone(marked(trade(rep(True), rep(True))))  # two reps only
        self.assertIsNone(marked(trade(rep(True), rep(True), rep(False), rep(False))))  # the last three count
        self.assertEqual(marked(trade(rep(False), rep(False), rep(True), rep(True))), 1)

    def test_only_counted_full_speed_reps_of_that_spot(self) -> None:
        two = rep(True), rep(True)
        for third in (rep(True, stage=0), rep(True, result="void"), rep(True, result="afk"), rep(True, scaffold=True),
                      rep(True, me=[9.0, 2.0, 3.0]), rep(True, label="B"), rep(True, map="de_nuke"),
                      {"event": "late_kill"}):
            self.assertIsNone(marked(trade(*two, third)), third)
        self.assertIsNone(marked({"drill": "peeks", "rows": [rep(True)] * 3}, {"drill": "trade"}))
        old = {k: v for k, v in rep(True).items() if k not in ("me", "killer")}
        self.assertIsNone(marked(trade(old, old, old)))  # a row from before says no spot

    def test_session_marks_from_his_history_not_a_tests(self) -> None:
        with tempfile.TemporaryDirectory() as d, mock.patch.object(history, "load", return_value=[
                trade(rep(True), rep(True), rep(True))]):
            T.spot_file("de_dust2", Path(d)).write_text(
                '[{"label": "A", "me": {"pos": [1, 2, 3], "weapon": "weapon_ak47"}, "killer": {"pos": [4, 5, 6]}}]')
            self.assertEqual(T.session("de_dust2", folder=Path(d))["spots"][0].get("stage0"), 1)
            self.assertNotIn("stage0", T.session("de_dust2", folder=Path(d), past=[])["spots"][0])


class LadderTest(unittest.TestCase):
    def test_a_seeded_spot_starts_full_and_still_drops(self) -> None:
        reps = [rep(False, stage_from=F.SOURCE), rep(False), rep(False), rep(False)]
        self.assertEqual(S.stages(reps), [1, 1, 1, 0])

    def test_seed_and_checks(self) -> None:
        self.assertEqual([s.get("stage0") for s in F.seed([{}, {}, {}])], [1, None, None])
        other = rep(True, spot=2, stage=0)
        first = rep(True, stage_from=F.SOURCE)
        self.assertTrue(dict(F.checks([other, first, rep(True)]))[F.CHECK])
        for bad in ([other], [other, rep(True), first], [first | {"stage": 0}], [first | {"me": None}],
                    [first | {"stage_from": "x"}], [first, other | {"stage_from": F.SOURCE}]):
            self.assertFalse(dict(F.checks(bad))[F.CHECK], bad)
        self.assertIn(F.CHECK, dict(T.test_checks([])))

    def test_a_seeded_first_spot_opens_the_next_band_at_the_start(self) -> None:
        reps = [rep(False, band=0, open=1), rep(True, spot=2, band=1, open=1)]
        self.assertFalse(B.bands_ok(reps))
        self.assertTrue(B.bands_ok([reps[0] | {"stage_from": F.SOURCE}, reps[1]]))

    def test_the_plugin_says_the_same(self) -> None:
        cs = ROOT / "plugins" / "TradeDrill"
        fast = (cs / "Model.Fast.cs").read_text()
        self.assertIn(f'row["stage_from"] = "{F.SOURCE}"', fast)
        self.assertIn('[JsonPropertyName("stage0")]', fast)
        main = (cs / "TradeDrill.cs").read_text()
        self.assertLess(main.index("StartFast("), main.index("_progress.Load("))
        self.assertIn(".Concat(_progress.FastRow(s, Counts(result)))", main)


if __name__ == "__main__":
    unittest.main()
