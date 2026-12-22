"""coach.tradestill: holding still before the TRADE! cue is not idle; the self-test's still rep."""
from __future__ import annotations

import unittest

from coach import tradestill as S
from coach.paths import ROOT


def row(result: str, spot: int = 1, run: int = 1, **kw: object) -> dict:
    return {"t": 100.0, "result": result, "spot": spot, "run": run, "secs": 0.8, "cue_s": 2.55,
            "test_still": False} | kw


class StillOkTest(unittest.TestCase):
    def rows(self, *mid: dict) -> list[dict]:
        return [row("lost"), {"event": "late_kill"}, row("afk", 2, why="idle", phase="wait", idle_s=8.0),
                row("traded", 2), *mid]

    def test_the_still_rep_ended_with_a_result(self) -> None:
        rs = self.rows(row("traded", 3, test_still=True))
        self.assertTrue(S.still_ok(rs))
        self.assertTrue(S.still_ok(self.rows(row("missed_unseen", 3, test_still=True))))
        self.assertEqual(S.checks(rs), [(S.CHECK, True)])

    def test_a_wrong_still_rep(self) -> None:
        self.assertFalse(S.still_ok(self.rows()))                                          # none
        self.assertFalse(S.still_ok(self.rows(*[row("traded", 3, test_still=True)] * 2)))  # two
        self.assertFalse(S.still_ok(self.rows(row("afk", 3, test_still=True))))           # paused
        self.assertFalse(S.still_ok(self.rows(row("void", 3, test_still=True))))
        self.assertFalse(S.still_ok(self.rows(row("traded", 3, test_still=True, secs=None))))  # never went Live
        self.assertFalse(S.still_ok(self.rows(row("traded", 3, test_still=True, cue_s=4.0))))
        self.assertFalse(S.still_ok(self.rows(row("traded", 3, test_still=True, cue_s=1.5))))  # cue before AfkS
        self.assertFalse(S.still_ok(self.rows(row("traded", 3, test_still=True),
                                              row("afk", 4, why="idle", phase="live", idle_s=2.0))))

    def test_the_plugin_holds_still_past_the_cue(self) -> None:
        cs = (ROOT / "plugins" / "TradeDrill" / "TradeDrill.Afk.cs").read_text()
        self.assertIn("TestStillCueS = 2.55f", cs)
        self.assertIn("const float WaitAfkS = 8f;", cs)
        self.assertIn("live ? _cueT ?? _repStart : _repStart", cs)


if __name__ == "__main__":
    unittest.main()
