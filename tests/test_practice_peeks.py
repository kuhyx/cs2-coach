"""coach.practice with the replayed peek drill: the local server, the plugin's result lines."""
from __future__ import annotations

import json
import unittest
from typing import ClassVar
from unittest import mock

import test_practice  # its fixtures; a module import, so its tests are not collected twice here

from coach import peekserver, serverdrills, serverplay
from coach import practice as P


class ReplayPeeksTest(unittest.TestCase):
    """The peeks drill on the local server (coach.peekserver), scored from the plugin's lines."""

    SERVER_T: ClassVar[dict] = {"map": "de_dust2", "id": None, "mode": None, "modes": None, "exec": None, "server": "peeks",
                "cmd": "exec cs2coach_peekreplay; connect 127.0.0.1:27115"}
    CONSOLE_T: ClassVar[dict] = {"map": "de_dust2", "id": None, "mode": None, "modes": None, "exec": "cs2coach_peeks_de_dust2",
                 "cmd": "game_type 0; game_mode 0; map de_dust2"}

    session = test_practice.PracticeTest.session

    def setUp(self) -> None:
        test_practice.PracticeTest.setUp(self)  # type: ignore[arg-type]  (its fixtures, not its tests)
        self.ready = True
        self.stopped: list[bool] = []
        srv = self.tmp / "srv"
        for p in [mock.patch.object(P, "_target", lambda d, server=True, avoid=(): dict(self.SERVER_T if server else self.CONSOLE_T)),
                  mock.patch.object(serverdrills, "write_session", lambda *a, **k: None),
                  mock.patch.object(serverdrills, "folder", lambda drill: srv),
                  mock.patch.object(peekserver, "start", lambda drill, mp: drill == "peeks"),
                  mock.patch.object(peekserver, "wait_ready", lambda drill, sid: self.ready),
                  mock.patch.object(peekserver, "stop", lambda force=False: self.stopped.append(force))]:
            p.start()
            self.addCleanup(p.stop)
        srv.mkdir()

    def results(self, reps: int, complete: bool = False) -> None:
        a = P._load_active()
        rows = [{"t": a["started"] + 60 + i, "session": a["server"], "result": "won" if i % 2 else "lost",
                 "won": bool(i % 2), "head_first": i % 4 == 1, "secs": 0.8, "shots": 6} for i in range(reps)]  # 6 bullets a rep
        if complete:
            rows.append({"t": a["started"] + 90, "session": a["server"], "event": "complete", "cleared": 3, "spots": 3})
        (self.tmp / "srv" / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))

    def test_scored_by_head_first_from_the_plugin(self) -> None:
        self.session("peeks", "de_dust2", "casual", 10.5, 3)
        self.assertTrue(P._load_active()["server"])
        self.results(12)
        ev = P.evidence(P._load_active())
        self.assertEqual((ev["log"]["won_pct"], ev["log"]["head_first_pct"]), (50.0, 25.0))
        self.assertEqual(P.finish()["logged"], 25.0)
        self.assertTrue(self.stopped)  # the session's end stops the server

    def test_all_spots_cleared_completes_before_the_minutes(self) -> None:
        self.session("peeks", "de_dust2", "casual", 3, 3)
        self.results(6, complete=True)
        ev = P.evidence(P._load_active())
        self.assertTrue(ev["verified"] and ev["log"]["complete"])
        self.assertTrue(P._complete(P._load_active(), ev))

    def test_an_idle_run_through_on_timeouts_is_not_complete(self) -> None:
        self.session("peeks", "de_dust2", "casual", 3, 3)
        self.results(6, complete=True)
        p = self.tmp / "srv" / "results.jsonl"
        p.write_text(p.read_text().replace('"won"', '"timeout"').replace('"lost"', '"timeout"'))
        ev = P.evidence(P._load_active())
        self.assertTrue(ev["log"]["complete"])
        self.assertFalse(ev["verified"])

    def test_played_needs_keys_on_the_map_when_the_key_log_runs(self) -> None:
        won = [{"result": "won"}]
        self.assertFalse(serverplay.played(won, {"active_min": 0, "inputs": True}))
        self.assertTrue(serverplay.played(won, {"active_min": 0, "inputs": False}))
        self.assertTrue(serverplay.played(won, {"active_min": 2, "inputs": True}))
        self.assertFalse(serverplay.played([{"result": "timeout"}, {"event": "complete"}], {"active_min": 5, "inputs": True}))
        self.assertFalse(serverplay.played([{"result": "no_move"}, {"event": "afk"}], {"active_min": 5, "inputs": False}))

    def test_timings_without_an_arrival_never_counts(self) -> None:
        """Keys on the map for the whole time, every run a timeout: not verified, "no arrivals"."""
        def ev(*results: str) -> dict:
            rows = [{"t": 60 + i, "session": "s", "route": i, "ok": x == "on pace", "secs": 9.0, "result": x}
                    for i, x in enumerate(results)] + [{"t": 99, "session": "s", "event": "complete"}]
            (self.tmp / "srv" / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
            e = {"active_min": 12, "need_min": 12.0, "inputs": True, "seen_map": True, "ok_time": True,
                 "ok_shots": True, "verified": True}
            serverdrills.evidence("timings", e, "s", [(0.0, 200.0)], "timings_recalled")
            return e
        e = ev("timeout", "timeout", "timeout")
        self.assertEqual((e["verified"], e["ok_reps"], e["why"]), (False, False, "no arrivals"))
        e = ev("timeout", "slow", "on pace")
        self.assertEqual((e["verified"], e["ok_reps"], e["score"]), (True, True, 1))
        self.assertNotIn("why", e)

    def test_server_that_never_comes_up_falls_back_to_the_console_cfg(self) -> None:
        self.ready = False
        a = P.start("peeks")
        self.assertIsNone(a["server"])
        self.assertEqual(a["exec"], "cs2coach_peeks_de_dust2")


if __name__ == "__main__":
    unittest.main()
