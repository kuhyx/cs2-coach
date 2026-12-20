"""coach.practice edge paths: no session, odd state files, refused finishes, tick upkeep, next drill.

Fixtures from test_practice (temp dirs for data, tracker, ledger, cfg; CS2/netcon faked);
the peek server's stop is faked too, so no systemctl ever runs.
"""
from __future__ import annotations

import time
import unittest
from datetime import date
from typing import ClassVar
from unittest import mock

import test_practice  # its fixtures; a module import, so its tests are not collected twice here

from coach import gui_data as G
from coach import peekserver
from coach import practice as P

GSI = {"provider": {"steamid": "1"}, "map": {"name": "de_mirage", "mode": "casual", "phase": "live"},
       "player": {"steamid": "1", "activity": "playing", "match_stats": {}, "state": {}}}


class FlowTest(unittest.TestCase):
    def setUp(self) -> None:
        test_practice.PracticeTest.setUp(self)  # type: ignore[arg-type]  (its fixtures, not its tests)
        self.stopped: list[bool] = []
        p = mock.patch.object(peekserver, "stop", lambda force=False: self.stopped.append(force))
        p.start()
        self.addCleanup(p.stop)

    def test_gsi_auth(self) -> None:
        self.assertFalse(P.gsi_auth_ok({"auth": {"token": "x"}}))
        self.assertFalse(P.gsi_auth_ok({}))
        self.assertTrue(P.gsi_auth_ok({"auth": {"token": P.gsi_token()}}))

    def active(self, drill: str, **extra: object) -> dict:
        a = {"drill": drill, "started": self.t0, "date": date.today().isoformat(), "how": "netcon",
             "map": "de_mirage", "id": None, "mode": None, "modes": None, "exec": None, "cmd": None,
             "stage": "run", "server": None, "minutes": 10} | extra
        P._save_active(a)
        return a

    def frozen(self, drill: str, **ev: object) -> dict:
        """A session waiting in the score stage, its evidence frozen."""
        return self.active(drill, stage="score", evidence={
            "verified": True, "score": None, "active_min": 10, "shots": 40, "ask_score": False} | ev)

    def refused(self, value: object = None) -> P.PracticeError:
        with self.assertRaises(P.PracticeError) as cm:
            P.finish(value)
        return cm.exception


class StateTest(FlowTest):
    def test_gsi_without_a_session_is_only_remembered(self) -> None:
        P.on_gsi(GSI)
        self.assertEqual(P.automatch.LAST_GSI[0]["map"], "de_mirage")
        self.assertFalse(P.SAMPLES.exists())
        self.assertEqual(P._samples(), [])

    def test_broken_sample_lines_are_skipped(self) -> None:
        P.SAMPLES.write_text('{"t": 1}\n{"t": 2, broken\n{"t": 3}\n')
        self.assertEqual([s["t"] for s in P._samples()], [1, 3])

    def test_no_input_log_folder(self) -> None:
        with mock.patch.object(P, "INPUTS", self.tmp / "missing"):
            self.assertEqual(P._input_logs(0), [])

    def test_unknown_drill(self) -> None:
        with self.assertRaises(P.PracticeError) as cm:
            P.start("no-such-drill")
        self.assertEqual(cm.exception.code, "drill")


class StartTest(FlowTest):
    def test_session_started_elsewhere_while_the_server_booted(self) -> None:
        def boot(drill: str, mp: str, minutes: float, **opts: object) -> str:
            self.active("dm")  # e.g. a second GUI request got in first
            return "sid"
        with mock.patch.object(P, "_target", lambda d, server=True, avoid=(): {"map": "de_dust2", "server": "peeks"}), \
                mock.patch.object(peekserver, "boot", boot), self.assertRaises(P.PracticeError) as cm:
            P.start("peeks")
        self.assertEqual((cm.exception.code, cm.exception.detail), ("busy", "Rule Deathmatch"))  # the one running, named

    def test_a_second_start_while_one_boots_is_busy(self) -> None:
        def boot(drill: str, mp: str, minutes: float, **opts: object) -> str:
            with self.assertRaises(P.PracticeError) as cm:
                P.start("dm")  # the lock window's start while the next-drill advance boots
            self.assertEqual((cm.exception.code, cm.exception.detail), ("busy", "Spray control AK/M4"))  # spray's, not dm
            return "sid"
        with mock.patch.object(P, "_target", lambda d, server=True, avoid=(): {"map": "de_dust2", "server": "spray",
                               "id": None, "mode": None, "modes": None, "exec": None, "cmd": None}), \
                mock.patch.object(peekserver, "boot", boot):
            self.assertEqual(P.start("spray")["server"], "sid")  # the first one goes on, on the server

    def test_cfg_sent_over_netcon_when_nothing_loads(self) -> None:
        t = {"map": None, "id": None, "mode": "deathmatch", "modes": None, "exec": "dm", "cmd": None}
        for up, sent in ((True, True), (False, False)):
            with mock.patch.object(P, "_target", lambda d, server=True, avoid=(): dict(t)), \
                    mock.patch.object(P.cs2ctl, "netcon", return_value=up) as nc:
                a = P.start("dm")
            nc.assert_called_once_with(["exec dm"])
            self.assertEqual(bool(a["cfg_sent"]), sent)
            self.assertEqual(bool(P._load_active()["cfg_sent"]), sent)
            P.abort()

    def test_abort_of_a_match_stops_the_recording(self) -> None:
        P.start("match")
        P.abort()
        self.assertEqual(self.video, ["stop"])  # not on its map yet: its video never started (coach.matchvideo)
        self.assertIsNone(P._load_active())
        self.assertTrue(self.stopped)  # the server's stop is always asked (it checks its mark)


class FinishTest(FlowTest):
    def test_nothing_running(self) -> None:
        self.assertEqual(self.refused().code, "none")

    def test_learned_lineups_are_saved(self) -> None:
        learned = [{"nade": "smoke", "pos": [1.0, 2.0, 3.0]}]
        self.frozen("nades", score=3, log={"learned": learned})
        with mock.patch.object(P.gamelog, "save_lineups") as save:
            self.assertEqual(P.finish()["logged"], 3)
        save.assert_called_once_with("de_mirage", learned)
        self.assertEqual(G.load_tracker()["sessions"][-1]["map"], "de_mirage")

    def test_typed_value_must_be_a_number(self) -> None:
        self.frozen("timings", ask_score=True)
        with self.assertRaises(G.BadRequest):
            P.finish("lots")
        self.assertEqual(G.load_tracker()["sessions"], [])

    def test_full_minutes_whose_finish_is_refused_stay_open(self) -> None:
        a = self.active("strafe", minutes=10)  # log-scored, all its minutes: logs itself, unless finish refuses
        ev = {"verified": True, "active_min": 10, "ask_score": False}
        with mock.patch.object(P, "finish", side_effect=P.PracticeError("noscore")):
            self.assertFalse(P._complete(a, ev))
        self.assertIsNotNone(P._load_active())

    def test_auto_scored_without_a_score_is_refused(self) -> None:
        self.frozen("spray", score=None)
        e = self.refused()
        self.assertEqual(e.code, "noscore")
        self.assertIsNotNone(P._load_active())  # left for the player


class TickTest(FlowTest):
    EV: ClassVar[dict] = {"verified": True, "seen_map": True, "on_map": False, "active_min": 10, "shots": 40,
                "ask_score": True, "score": None}

    def test_waiting_for_a_typed_score_is_left_alone(self) -> None:
        self.frozen("timings", ask_score=True)
        with mock.patch.object(P, "evidence", side_effect=AssertionError("not evaluated")):
            P.tick()
        self.assertEqual(P._load_active()["stage"], "score")

    def test_stale_session_is_dropped(self) -> None:
        self.active("strafe", started=time.time() - P.MAX_SESSION - 1)
        P.tick()
        self.assertIsNone(P._load_active())

    def test_self_scored_left_the_map_waits_for_the_result(self) -> None:
        self.active("timings")
        with mock.patch.object(P, "evidence", return_value=dict(self.EV)):
            P.tick()  # finish() refuses with "score": swallowed, the app asks for the number
        a = P._load_active()
        self.assertEqual(a["stage"], "score")
        self.assertEqual(G.load_tracker()["sessions"], [])

    def test_left_the_map_logs_and_moves_on_while_cs2_runs(self) -> None:
        for cs2, moved in ((True, ["spray"]), (False, [])):
            self.active("spray", minutes=12)  # short of its full minutes: only leaving logs it
            ev = dict(self.EV, ask_score=False, score=7, cs2=cs2)
            with mock.patch.object(P, "evidence", return_value=ev), \
                    mock.patch.object(P, "_advance", side_effect=lambda d: d) as adv:
                P.tick()
            self.assertEqual([c.args[0] for c in adv.call_args_list], moved)  # closed CS2: he is done
            self.assertEqual(G.load_tracker()["sessions"][-1]["value"], 7)
            self.assertIsNone(P._load_active())

    def test_tick_collects_demos_once_the_server_is_down(self) -> None:
        with mock.patch.object(P.peekserver, "running", return_value=True), \
                mock.patch.object(P.recording, "collect") as collect:
            P.tick()
        collect.assert_called_once_with(True)

    def test_complete_only_for_auto_scored_drills_with_a_log(self) -> None:
        a = self.active("timings")
        with mock.patch.object(P, "_drill", return_value={"id": "timings", "score": "self", "minutes": 15}):
            self.assertFalse(P._complete(a, dict(self.EV)))  # self-scored: the player types it
        a = self.active("spray")
        self.assertFalse(P._complete(a, dict(self.EV)))  # no log line: typed as well
        self.assertIsNotNone(P._load_active())

    def test_complete_refused_by_finish(self) -> None:
        a = self.active("spray")
        ev = dict(self.EV, ask_score=False)
        with mock.patch.object(P, "evidence", return_value=ev):
            self.assertFalse(P._complete(a, ev))  # no score: finish refuses, nothing logged
        self.assertEqual(G.load_tracker()["sessions"], [])


class NextDrillTest(FlowTest):
    def test_next_undone_drill_after_this_one(self) -> None:
        items = [{"drill": "strafe", "done": True}, {"drill": "spray"}, {"drill": "dm"}]
        with mock.patch.object(P.today, "today", return_value={"items": items}):
            self.assertEqual(P.next_drill("spray"), "dm")
            self.assertEqual(P.next_drill("strafe"), "spray")
        with mock.patch.object(P.today, "today", return_value={"items": items[:1]}):
            self.assertIsNone(P.next_drill("strafe"))

    def test_advance_that_cannot_start_leaves_it_to_the_app(self) -> None:
        self.active("strafe")
        with mock.patch.object(P, "next_drill", return_value="spray"):
            P._advance("strafe")  # still busy: start refuses, swallowed
        self.assertEqual(P._load_active()["drill"], "strafe")


if __name__ == "__main__":
    unittest.main()
