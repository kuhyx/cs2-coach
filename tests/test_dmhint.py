"""coach.dmhint.hint, the live hint and the 'no_queue' end: DM waits in the menu for him to queue."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from coach import dmconsole, dmhint, dmopen, dmvideo, dmwarn, history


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
        self.assertEqual(dmhint.hint(a, ev | {"rules": rules}), "Not your gun (knife, deagle): 3 kills not counted")  # one sentence
        self.assertEqual(dmconsole.LOG.read_text().split(" ", 1)[1], "Spray past 5 bullets: tap or burst\n")  # the rest: his console
        dmhint.hint(a, ev | {"rules": rules})
        self.assertEqual(len(dmconsole.LOG.read_text().splitlines()), 1)  # once per session
        dmhint.hint({"drill": "dm", "started": 1.0}, ev | {"rules": rules})
        self.assertEqual(len(dmconsole.LOG.read_text().splitlines()), 2)  # and again in the next
        self.assertIsNone(dmhint.warning({"lost": {"not headshots": 4} | {k: 3 for k in dmopen.LOST.values()}, "checks": [{"what": "bursts past 5 bullets (%)", "ok": None}]}))
        self.assertIsNone(dmhint.warning({"lost": {"released stop (slid)": 3}}))  # an old session's name: no gun


def fault(f: str, n: int) -> dict:
    return {"n": 20, "moving_pct": 30.0, "counter_pct": 0.0, "fault": f, "fault_n": n}


class MovingTest(unittest.TestCase):
    """His last 20 first shots: their dominant fault over 15 % is named, with its fix (coach.dmfault)."""

    def test_recent_needs_twenty_first_shots(self) -> None:
        self.assertIsNone(dmhint.recent([(float(i), "moving") for i in range(19)]))
        shots = [(0.0, "still")] * 5 + [(1.0, "moving")] * 8 + [(2.0, "counter")] * 3 + [(3.0, "release")] * 6
        self.assertEqual(dmhint.recent(shots, {1.0: "ws"}),
                         {"n": 20, "moving_pct": 40.0, "counter_pct": 15.0, "fault": "ws", "fault_n": 8})

    def test_warning_by_fault(self) -> None:
        self.assertIsNone(dmhint.warning({"recent": fault("release", 3)}))  # 15 %: none
        self.assertEqual(dmhint.warning({"recent": fault("release", 9)}), "Let-go stops 9/20: TAP the other key, then click")
        self.assertEqual(dmhint.warning({"recent": fault("ad", 6)}), "Shooting mid-strafe 6/20")
        self.assertIsNone(dmhint.warning({"recent": {"n": 15, "moving_pct": 40.0, "counter_pct": 0.0}}))  # an old look
        self.assertIsNone(dmhint.warning({"recent": None}))

    def test_before_the_tallies_on_the_map(self) -> None:
        rules = {"lost": {"weapon_knife": 1}, "recent": fault("ws", 4)}
        self.assertEqual(dmhint.hint({"drill": "dm", "started": 0.0}, {"seen_map": True, "rules": rules}, now=10.0),
                         "Shooting while walking forward 4/20: S to stop")
        self.assertIn("Not your gun (knife): 1 kills not counted", dmconsole.LOG.read_text())

    def test_held_for_thirty_seconds_then_cleared(self) -> None:
        a = {"drill": "dm", "started": 100.0}

        def at(now: float, f: str, n: int) -> str | None:
            return dmhint.hint(a, {"seen_map": True, "rules": {"recent": fault(f, n)}}, now=now)
        with mock.patch.object(dmwarn, "_play") as play, mock.patch.object(dmvideo, "look", return_value=None):
            self.assertEqual(at(200.0, "release", 8), "Let-go stops 8/20: TAP the other key, then click")
            self.assertEqual(at(215.0, "release", 2), "Let-go stops 8/20: TAP the other key, then click")  # until the next look
            self.assertIsNone(at(230.0, "release", 2))
            self.assertEqual(play.call_count, 1)
            self.assertEqual(at(260.0, "release", 4), "Let-go stops 4/20: TAP the other key, then click")
            self.assertEqual(play.call_count, 2)  # on again: a sound again
            self.assertEqual(at(290.0, "release", 5), "Let-go stops 5/20: TAP the other key, then click")
            self.assertEqual(play.call_count, 2)  # the same fault: no sound
            self.assertEqual(at(320.0, "ad", 8), "Shooting mid-strafe 8/20")
            self.assertEqual(play.call_count, 3)  # another fault: a sound

    def test_none_once_scored(self) -> None:
        rules = {"recent": fault("ad", 9)}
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
