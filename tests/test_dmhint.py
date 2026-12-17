"""coach.dmdrill.hint, the live hint and the 'no_queue' end: DM waits in the menu for him to queue."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from coach import dmdrill, history


class HintTest(unittest.TestCase):
    def test_queue_then_the_offer(self) -> None:
        a = {"drill": "dm", "started": 100.0}
        menu = {"seen_map": False, "cs2": True}
        self.assertEqual(dmdrill.hint(a, menu, now=101.0), dmdrill.QUEUE)
        self.assertEqual(dmdrill.hint(a, menu, now=100.0 + dmdrill.NO_QUEUE_S), dmdrill.NO_QUEUE)
        self.assertIn("PLAY > Deathmatch", dmdrill.QUEUE)

    def test_none_in_a_game_or_for_other_drills(self) -> None:
        self.assertIsNone(dmdrill.hint({"drill": "dm", "started": 0.0}, {"seen_map": True}, now=5.0))
        self.assertIsNone(dmdrill.hint({"drill": "xhair", "started": 0.0}, {"seen_map": False}, now=5.0))

    def test_now_defaults_to_the_clock(self) -> None:
        with mock.patch.object(dmdrill.time, "time", return_value=1000.0):
            self.assertEqual(dmdrill.hint({"drill": "dm", "started": 0.0}, {}), dmdrill.NO_QUEUE)


class WarningTest(unittest.TestCase):
    def test_on_the_map_the_rule_he_breaks(self) -> None:
        a, ev = {"drill": "dm", "started": 0.0}, {"seen_map": True}
        self.assertIsNone(dmdrill.hint(a, ev))
        rules = {"lost": {"weapon_knife": 2, "weapon_deagle": 1, "not headshots": 4},
                 "checks": [{"what": "bursts past 5 bullets (%)", "ok": False}, {"what": "your guns (% of kills)", "ok": False}]}
        self.assertEqual(dmdrill.hint(a, ev | {"rules": rules}),
                         "Not your gun (knife, deagle): 3 kills not counted · Spray past 5 bullets: tap or burst")
        self.assertIsNone(dmdrill.warning({"lost": {"not headshots": 4, dmdrill.MOVING: 3}, "checks": [{"what": "bursts past 5 bullets (%)", "ok": None}]}))


class LiveTest(unittest.TestCase):
    def test_live_carries_the_hint(self) -> None:
        from coach import practice as P
        a = {"drill": "dm", "started": 0.0, "stage": "run"}
        with mock.patch.object(P, "_load_active", return_value=a), \
                mock.patch.object(P, "evidence", return_value={"seen_map": False}), \
                mock.patch.object(dmdrill.time, "time", return_value=10.0):
            self.assertEqual(P.live()["hint"], dmdrill.QUEUE)


class NoQueueTest(unittest.TestCase):
    def _record(self, a: dict, ev: dict, why: str = "dropped") -> str:
        with tempfile.TemporaryDirectory() as d:
            act = Path(d) / "active.json"
            act.write_text(json.dumps(a))
            with mock.patch.object(history, "HISTORY", Path(d) / "h.jsonl"):
                row = history.record(act, why, lambda _a: ev)
        assert row is not None
        return row["why"]

    def test_a_dm_dropped_in_the_menu_is_no_queue(self) -> None:
        self.assertEqual(self._record({"drill": "dm"}, {"seen_map": False}), "no_queue")

    def test_otherwise_unchanged(self) -> None:
        self.assertEqual(self._record({"drill": "dm"}, {"seen_map": True}), "dropped")
        self.assertEqual(self._record({"drill": "strafe"}, {"seen_map": False}), "dropped")
        self.assertEqual(self._record({"drill": "dm"}, {"seen_map": False}, "stale"), "stale")
