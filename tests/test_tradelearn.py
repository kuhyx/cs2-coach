"""The trade drill's learned swing point (review 1798831481): coach.tradelearn, plugins/TradeDrill/TradeDrill.Learn.cs."""
from __future__ import annotations

import json
import unittest

from coach import history, skipped, tradereach
from coach import tradelearn as L
from coach import tradeswing as S
from coach.paths import ROOT

ME, KILLER = [1005, 2380, 27.5], [354.9, 1850.2, 95.8]
SPOT = {"label": "Mate down at Bombsite A", "me": {"pos": ME, "ang": [0, -148.6], "weapon": "ak47"}, "killer": {"pos": KILLER}}
AT = [773.0, 2380.0, 36.4]


def named(event: str = "no_trade_spot", spot: int | None = 2, **kw: object) -> dict:
    return {"event": event, "map": "de_dust2", "spot": spot, "label": SPOT["label"], "me": ME, "killer": KILLER} | kw


def trade(x: float, traded: bool = True, spot: int = 2) -> dict:
    return {"spot": spot, "result": "traded" if traded else "lost", "traded": traded, "saw_pos": [x, 2380, 36.4]}


class PointTest(unittest.TestCase):
    def test_median_of_his_traded_reps_on_that_spot(self) -> None:
        today = {"drill": "trade", "rows": [named(), trade(653), trade(773), trade(775), trade(9, traded=False),
                                            trade(9, spot=3), {"spot": 2, "result": "traded", "traded": True}, "junk"]}
        later = {"drill": "trade", "rows": [named(L.EVENT), trade(777)]}
        probe = {"drill": "trade", "rows": [named(spot=None, probe=True), trade(1)]}
        got = L.add("de_dust2", [SPOT, SPOT | {"label": "other"}], [today, later, probe, {"drill": "peeks", "rows": [named(), trade(1)]}])
        self.assertEqual(got[0]["swing_at"], [774.0, 2380, 36.4])
        self.assertNotIn("swing_at", got[1])
        self.assertNotIn("swing_at", L.add("de_mirage", [SPOT], [today])[0])

    def test_a_session_sends_it_and_keeps_the_spot(self) -> None:
        other = SPOT | {"label": "Mate down at Long A"}
        recs = [{"drill": "trade", "rows": [named(), trade(773)]}, {"drill": "trade", "rows": [named()]}]
        history.HISTORY.write_text("".join(json.dumps(r) + "\n" for r in recs))
        self.assertEqual(tradereach.past(), [])  # a later session without a trade there does not drop it
        got, plan = tradereach.keep("de_dust2", [SPOT, other])
        self.assertEqual((got[0]["swing_at"], got[1], plan), (AT, other, {}))
        self.assertNotIn("swing_at", tradereach.keep("de_dust2", [SPOT], [])[0][0])  # the self-test's past: []


def rep(**kw: object) -> dict:
    return {"spot": 3, "result": "traded", "swing_learned": True, "los_from_start": False, "swing_u": 300,
            "ring": True, "hint": False, "from_sight": True} | kw


class CheckTest(unittest.TestCase):
    ROWS = [{"event": L.EVENT, "spot": 3, "swing_u": 300}, rep(result="void", from_sight=False), rep(),
            rep(ring=False), rep(hint=True), {"spot": 1, "result": "lost"}]

    def ok(self, rows: list[dict]) -> bool:
        return dict(L.checks(rows))[L.CHECK]

    def test_checks(self) -> None:
        self.assertTrue(self.ok(self.ROWS))
        self.assertFalse(self.ok([rep()]))  # the plugin logs "ring" and never used the point sent
        self.assertFalse(self.ok(self.ROWS[:1]))
        for bad in (rep(ring=False), rep(hint=True), rep(from_sight=False), rep(swing_u=None)):
            self.assertFalse(self.ok([self.ROWS[0], bad]))
        self.assertFalse(self.ok([*self.ROWS, rep()]))  # a second ring without a hint
        self.assertFalse(self.ok([*self.ROWS, named(spot=3)]))

    def test_no_check_on_rows_from_before_it(self) -> None:
        self.assertEqual(L.checks([{"result": "traded"}]), [])
        self.assertIn(L.CHECK, dict(S.checks([rep()])))


class StageTest(unittest.TestCase):
    def test_the_second_spot_is_blind_with_a_point_beside_him(self) -> None:
        s = {"me": {"pos": [0, 0, 5], "ang": [0, 0]}, "killer": {"pos": [1, 1, 1]}}
        a, b, c = S.stage([s, s, s], [s])
        self.assertEqual((len(a["probes"]), b["test_blind"], b["swing_at"], c), (1, True, [0.0, 300.0, 5], s))
        self.assertNotIn("test_blind", skipped.stage("TradeDrill", {"spots": [a, b, c]})["spots"][2])  # its skip copy
        self.assertTrue(S.fine(rep(swing_u=354)))
        self.assertFalse(S.fine(rep(swing_u=None)))


class PluginTest(unittest.TestCase):
    def test_the_names_are_the_plugins(self) -> None:
        cs = (ROOT / "plugins" / "TradeDrill" / "TradeDrill.Learn.cs").read_text()
        for word in (f'["event"] = "{L.EVENT}"', 'JsonPropertyName("swing_at")', 'JsonPropertyName("test_blind")'):
            self.assertIn(word, cs)
        rows = (ROOT / "plugins" / "TradeDrill" / "TradeDrill.Swing.cs").read_text()
        self.assertIn('(f["swing_learned"], f["ring"])', rows)
