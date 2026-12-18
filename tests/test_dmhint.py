"""coach.dmhint.hint, the live hint and the 'no_queue' end: DM waits in the menu for him to queue."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from coach import dmhint, dmopen, dmvideo, dmwarn, history


class HintTest(unittest.TestCase):
    def test_queue_then_the_offer(self) -> None:
        a = {"drill": "dm", "started": 100.0}
        menu = {"seen_map": False, "cs2": True}
        self.assertEqual(dmhint.hint(a, menu, now=101.0), dmhint.QUEUE)
        self.assertEqual(dmhint.hint(a, menu, now=100.0 + dmhint.NO_QUEUE_S), dmhint.NO_QUEUE)
        self.assertIn("PLAY > Deathmatch", dmhint.QUEUE)

    def test_none_in_a_game_or_for_other_drills(self) -> None:
        self.assertIsNone(dmhint.hint({"drill": "dm", "started": 0.0}, {"seen_map": True}, now=5.0))
        self.assertIsNone(dmhint.hint({"drill": "xhair", "started": 0.0}, {"seen_map": False}, now=5.0))

    def test_now_defaults_to_the_clock(self) -> None:
        with mock.patch.object(dmhint.time, "time", return_value=1000.0):
            self.assertEqual(dmhint.hint({"drill": "dm", "started": 0.0}, {}), dmhint.NO_QUEUE)


class WarningTest(unittest.TestCase):
    def test_on_the_map_the_rule_he_breaks(self) -> None:
        a, ev = {"drill": "dm", "started": 0.0}, {"seen_map": True}
        self.assertIsNone(dmhint.hint(a, ev))
        rules = {"lost": {"weapon_knife": 2, "weapon_deagle": 1, "not headshots": 4},
                 "checks": [{"what": "bursts past 5 bullets (%)", "ok": False}, {"what": "your guns (% of kills)", "ok": False}]}
        self.assertEqual(dmhint.hint(a, ev | {"rules": rules}),
                         "Not your gun (knife, deagle): 3 kills not counted · Spray past 5 bullets: tap or burst")
        self.assertIsNone(dmhint.warning({"lost": {"not headshots": 4} | {k: 3 for k in dmopen.LOST.values()}, "checks": [{"what": "bursts past 5 bullets (%)", "ok": None}]}))


class MovingTest(unittest.TestCase):
    """His last 15 first shots: over 15 % on the move warns, over 25 % with his counter share."""

    def test_recent_needs_fifteen_first_shots(self) -> None:
        self.assertIsNone(dmhint.recent([(float(i), "moving") for i in range(14)]))
        shots = [(0.0, "still")] * 5 + [(1.0, "moving")] * 6 + [(2.0, "counter")] * 3 + [(3.0, "release")] * 6
        self.assertEqual(dmhint.recent(shots), {"n": 15, "moving_pct": 40.0, "counter_pct": 20.0})

    def test_warning_by_share(self) -> None:
        def warn(mv: float, ctr: float = 10.0) -> str | None:
            return dmhint.warning({"recent": {"n": 15, "moving_pct": mv, "counter_pct": ctr}})
        self.assertIsNone(warn(15.0))
        self.assertEqual(warn(20.0), "STOP before click: last 15 moving 20 %")
        self.assertEqual(warn(25.0), "STOP before click: last 15 moving 25 %")
        self.assertEqual(warn(30.0, 5.0), "STOP before click: last 15 moving 30 % (counter-strafed 5 %)")
        self.assertIsNone(dmhint.warning({"recent": None}))

    def test_after_the_other_warnings_on_the_map(self) -> None:
        rules = {"lost": {"weapon_knife": 1}, "recent": {"n": 15, "moving_pct": 20.0, "counter_pct": 50.0}}
        self.assertEqual(dmhint.hint({"drill": "dm", "started": 0.0}, {"seen_map": True, "rules": rules}, now=10.0),
                         "Not your gun (knife): 1 kills not counted · STOP before click: last 15 moving 20 %")

    def test_held_for_thirty_seconds_then_cleared(self) -> None:
        a = {"drill": "dm", "started": 100.0}

        def at(now: float, mv: float) -> str | None:
            ev = {"seen_map": True, "rules": {"recent": {"n": 15, "moving_pct": mv, "counter_pct": 0.0}}}
            return dmhint.hint(a, ev, now=now)
        with mock.patch.object(dmwarn, "_play") as play, mock.patch.object(dmvideo, "look", return_value=None):
            self.assertEqual(at(200.0, 40.0), "STOP before click: last 15 moving 40 % (counter-strafed 0 %)")
            self.assertEqual(at(215.0, 10.0), "STOP before click: last 15 moving 40 % (counter-strafed 0 %)")  # until the next look
            self.assertIsNone(at(230.0, 10.0))
            self.assertEqual(play.call_count, 1)
            self.assertEqual(at(260.0, 20.0), "STOP before click: last 15 moving 20 %")
            self.assertEqual(play.call_count, 2)  # on again: a sound again

    def test_none_once_scored(self) -> None:
        rules = {"recent": {"n": 15, "moving_pct": 40.0, "counter_pct": 0.0}}
        with mock.patch.object(dmwarn, "held") as held:
            self.assertIsNone(dmhint.hint({"drill": "dm", "started": 0.0, "stage": "score"}, {"seen_map": True, "rules": rules}))
        held.assert_not_called()


class LiveTest(unittest.TestCase):
    def test_live_carries_the_hint(self) -> None:
        from coach import practice as P
        a = {"drill": "dm", "started": 0.0, "stage": "run"}
        with mock.patch.object(P, "_load_active", return_value=a), \
                mock.patch.object(P, "evidence", return_value={"seen_map": False}), \
                mock.patch.object(dmhint.time, "time", return_value=10.0):
            self.assertEqual(P.live()["hint"], dmhint.QUEUE)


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
