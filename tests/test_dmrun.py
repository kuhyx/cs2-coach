"""coach.dmrun: the DM session's running moving share on the strip and a bell on each moving first shot."""
from __future__ import annotations

import contextlib
import fcntl
import io
import json
import unittest
from unittest import mock

from coach import dmhint, dmlast, dmlate, dmrun, dmvideo, dmwarn, dmwatch
from tests.test_dmstrip import dmstrip


def tap(n: int, mv: float | None, moving_n: int = 0, **kw: object) -> dict:
    return {"first_shots": n, "moving_pct": mv, "moving_n": moving_n, **kw}


class RunningTest(unittest.TestCase):
    def test_from_the_tenth_first_shot(self) -> None:
        self.assertIsNone(dmrun.running(tap(9, 40.0)))
        self.assertIsNone(dmrun.running(tap(10, None)))
        self.assertIsNone(dmrun.running({"first_shots": 20, "moving_pct": 40.0}))  # "hs": no moving_n
        self.assertEqual(dmrun.running(tap(10, 10.0)), "Moving: 10 % (≤ 15)")
        self.assertEqual(dmrun.running(tap(10, 15.0)), "Moving: 15 % (≤ 15)")
        self.assertEqual(dmrun.running(tap(12, 40.9)), "Moving: 41 % (≤ 15)")
        # the strip names his fault already: no second "stop" on it
        self.assertEqual(dmrun.running(tap(20, 40.9, recent={"moving_pct": 40.0})), "Moving: 41 % (≤ 15)")

    def test_on_the_strip_after_the_fault(self) -> None:
        rules = tap(20, 30.0, 6, recent={"n": 20, "moving_pct": 20.0, "counter_pct": 50.0, "fault": "ad", "fault_n": 4})
        with mock.patch.object(dmvideo, "look", return_value=None):
            self.assertEqual(dmhint.hint({"drill": "dm", "started": 0.0}, {"seen_map": True, "rules": rules}, now=10.0),
                             "Strafing 4/20")  # one sentence
            self.assertEqual(dmhint.hint({"drill": "dm", "started": 1.0}, {"seen_map": True, "rules": tap(20, 30.0, 6)}, now=10.0),
                             "Moving: 30 % (≤ 15)")
        self.assertEqual(dmhint.warning(tap(10, 20.0)), "Moving: 20 % (≤ 15)")


class BellTest(unittest.TestCase):
    def test_a_bell_each_time_his_moving_first_shots_grew(self) -> None:
        with mock.patch.object(dmwarn, "_play") as play:
            dmrun.bell(1.0, None)  # "hs": none
            self.assertFalse(dmrun.STATE.exists())
            dmrun.bell(1.0, 0)  # on the map, none yet: noted, silent
            dmrun.bell(1.0, 0)
            play.assert_not_called()
            dmrun.bell(1.0, 1)
            dmrun.bell(1.0, 1)  # the next poll (or the app's gui): heard already
            dmrun.bell(1.0, 3)  # two in one poll: one bell
            self.assertEqual(play.call_args_list, [mock.call(dmrun.SHOT)] * 2)
            dmrun.bell(2.0, 2)  # a new session: counted from 0
            self.assertEqual(play.call_count, 3)
            dmrun.bell(3.0, 0)
            self.assertEqual(play.call_count, 3)

    def test_a_broken_state_counts_from_zero(self) -> None:
        dmrun.STATE.parent.mkdir(parents=True, exist_ok=True)
        with mock.patch.object(dmwarn, "_play") as play:
            dmrun.STATE.write_text("[")
            dmrun.bell(1.0, 1)
            dmrun.STATE.write_text("[]")
            dmrun.bell(1.0, 1)
            self.assertEqual(play.call_count, 2)

    def test_silent_while_a_strip_rings_and_just_after_it(self) -> None:
        with mock.patch.object(dmwarn, "_play") as play, mock.patch.object(dmrun.time, "time") as now:
            now.return_value = 100.0
            with dmwatch.LOCK.open("a") as f:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)  # the strip runs
                dmrun.bell(1.0, 1)
                dmrun.bell(1.0, 2)
                self.assertEqual(json.loads(dmrun.STATE.read_text()), {"started": 1.0, "moving": 2, "strip": True})
            dmrun.bell(1.0, 2)  # it went
            now.return_value = 105.0
            dmrun.bell(1.0, 3)  # its last click reaches the key log now: it rang for that one
            play.assert_not_called()
            now.return_value = 100.0 + dmrun.QUIET_S
            dmrun.bell(1.0, 3)
            play.assert_not_called()
            dmrun.bell(1.0, 4)  # no strip: the poll's bell again
            dmrun.bell(1.0, 4)
            play.assert_called_once_with(dmrun.SHOT)
            with dmwatch.LOCK.open("a") as f:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)  # started again (coach.dmwatch)
                dmrun.bell(1.0, 5)
            play.assert_called_once()

    def test_the_last_sessions_strip_silences_no_other_session(self) -> None:
        dmrun.STATE.write_text(json.dumps({"started": 1.0, "moving": 4, "strip": True}))
        with mock.patch.object(dmwarn, "_play") as play:
            dmrun.bell(2.0, 1)
            play.assert_called_once_with(dmrun.SHOT)

    def test_hint_rings_on_the_map_not_once_scored(self) -> None:
        ev = {"seen_map": True, "rules": tap(4, 50.0, 2)}
        with mock.patch.object(dmrun, "bell") as bell, mock.patch.object(dmvideo, "look", return_value=None):
            self.assertIsNone(dmhint.hint({"drill": "dm", "started": 5.0}, ev, now=10.0))
            dmhint.hint({"drill": "dm", "started": 5.0, "stage": "score"}, ev, now=20.0)
        bell.assert_called_once_with(5.0, 2)


class ClickTest(unittest.TestCase):
    """The strip's bell, through tools/dmstrip.py heard() as his keys and clicks reach it."""

    def setUp(self) -> None:
        self.st = {"on": True, "started": 1.0, "text": None}
        self.live, self.watch = dmlast.Live(), dmlate.Watch()
        self.live.context("weapon_ak47", 100)
        self.t = 0
        patch = mock.patch.object(dmwarn, "_play")
        self.play = patch.start()
        self.addCleanup(patch.stop)

    def hear(self, ms: int, kind: str, code: str) -> int:
        """One event: how many bells it rang."""
        had = self.play.call_count
        with contextlib.redirect_stdout(io.StringIO()):
            dmstrip.heard(self.st, self.live, self.watch, (self.t + ms, kind, code))
        return self.play.call_count - had

    def shot(self, moving: bool) -> list[int]:
        """A first shot 3 s after the last one, running right or standing: the bells of its press, click, releases."""
        self.t += 3000
        keys = [(0, "k+", "d")] * moving + [(600, "b+", "1"), (650, "b-", "1")] + [(700, "k-", "d")] * moving
        return [self.hear(*ev) for ev in keys]

    def test_a_moving_first_shot_rings_at_the_click_a_still_one_does_not(self) -> None:
        self.assertEqual(self.shot(moving=True), [0, 1, 0, 0])
        self.assertRegex(self.st["text"], r"^\d+ moving, 1/1$")  # the red line, at the same click
        self.play.assert_called_once_with(dmrun.SHOT)
        self.assertEqual(self.shot(moving=False), [0, 0])
        self.assertEqual(self.st["text"], "0 still, 1/2")
        self.assertEqual(self.shot(moving=True), [0, 1, 0, 0])

    def test_a_later_tap_of_the_same_fight_does_not_ring(self) -> None:
        self.hear(0, "k+", "d")
        self.assertEqual([self.hear(600, "b+", "1"), self.hear(650, "b-", "1"), self.hear(800, "b+", "1")], [1, 0, 0])

    def test_no_bell_dead_on_the_scoreboard_in_the_menu_or_out_of_cs2(self) -> None:
        self.live.context("weapon_ak47", 0)
        self.assertEqual(sum(self.shot(moving=True)), 0)
        self.live.context("weapon_ak47", 100)
        self.live.board.cursor = True
        self.assertEqual(sum(self.shot(moving=True)), 0)
        self.live.board.cursor = False
        for off in ({"on": False}, {"away": True}):
            with mock.patch.dict(self.st, off):
                self.assertEqual(sum(self.shot(moving=True)), 0, off)
        self.assertIsNone(self.st["text"])  # none of them was a shot on the strip either
        self.assertEqual(sum(self.shot(moving=True)), 1)

    def test_no_bell_once_scored_or_under_hs(self) -> None:
        self.st["started"] = None  # the session is being scored
        self.assertEqual(sum(self.shot(moving=True)), 0)
        self.st["started"], self.live.rule = 1.0, "hs"  # as the poll: moving is no fault there
        self.assertEqual(sum(self.shot(moving=True)), 0)
        self.assertRegex(self.st["text"], "moving")
