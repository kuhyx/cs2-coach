"""coach.automatch: a ranked match he queued on his own opens a match session (kuhy, 2026-12-18:
"a + b please"), through practice.on_gsi, and ends once he is off it."""
from __future__ import annotations

import json
import time
import unittest
from unittest import mock

import test_practice  # its fixtures; a module import, so its tests are not collected twice here

from coach import cs2ctl, peekserver
from coach import ledger as L
from coach import practice as P


class AutoMatchTest(unittest.TestCase):
    session = test_practice.PracticeTest.session

    def setUp(self) -> None:
        test_practice.PracticeTest.setUp(self)  # type: ignore[arg-type]  (its fixtures, not its tests)

    def post(self, mapname: str | None, mode: str = "competitive", me: str = "1") -> None:
        P.on_gsi({"provider": {"steamid": "1"}, "map": {"name": mapname, "mode": mode} if mapname else {},
                  "player": {"steamid": me}})

    def arrive(self, mapname: str, mode: str = "competitive") -> dict | None:
        self.post(None)  # the main menu, then the match's map
        self.post(mapname, mode)
        return P._load_active()

    def test_a_ranked_match_he_queued_opens_a_match_session_that_pays_the_lock(self) -> None:
        self.t0 = time.time() - 1400
        a = self.arrive("de_dust2", "scrimcomp2v2")
        self.assertEqual((a["drill"], a["auto"], a["modes"], a["map"]), ("match", True, ["scrimcomp2v2"], "de_dust2"))
        self.assertEqual(self.video, [])  # no video: the GSI thread opened it
        with mock.patch.object(P, "start", lambda drill: P._load_active()):
            self.session("match", "de_dust2", "scrimcomp2v2", 21, 3)
        self.assertIsNone(P._tick())  # 130 s off it: it ends, and no drill starts after it
        self.assertIsNone(P._load_active())
        rows = json.loads(L.LEDGER.read_text())["entries"]
        self.assertEqual({r["detail"]["drill"] for r in rows}, {"match"})
        self.assertGreaterEqual(sum(r["detail"]["active_min"] for r in rows), 17)

    def test_an_auto_match_runs_on_while_he_plays_it(self) -> None:
        self.arrive("de_mirage")
        self.post("de_mirage")
        self.assertIsNone(P._tick())
        self.assertTrue(P._load_active()["auto"])
        with self.assertRaises(P.PracticeError) as cm:  # in the match: no drill now
            P.start("strafe")
        self.assertEqual(cm.exception.code, "busy")

    def test_a_drill_start_ends_his_match_once_he_left_it(self) -> None:
        self.arrive("de_mirage")
        self.post(None)  # back in the menu
        self.assertEqual(P.start("strafe")["drill"], "strafe")  # the empty match session dropped

    def test_no_auto_match_off_ranked_or_where_a_drill_left_him(self) -> None:
        self.post("de_dust2")  # the map the coach found at its first post: maybe a drill's
        self.post("de_dust2")
        self.assertIsNone(P._load_active())
        for mapname, mode in (("workshop/1/aim_botz", "competitive"), ("de_dust2", "deathmatch"),
                              ("de_dust2", "casual")):
            self.assertIsNone(self.arrive(mapname, mode))
        self.post(None)
        self.post("de_inferno", me="2")  # spectating someone else
        self.assertIsNone(P._load_active())
        with mock.patch.object(peekserver, "running", lambda: True):
            self.assertIsNone(self.arrive("de_dust2"))  # the coach's own server
        with mock.patch.object(cs2ctl, "demo_open", lambda: True):
            self.assertIsNone(self.arrive("de_ancient"))  # a demo, not a match
        with mock.patch.object(P.automatch, "last_end", lambda: time.time() + 1):
            self.assertIsNone(self.arrive("de_nuke"))  # a session ended after he got there

    def test_the_last_end_is_the_history_line(self) -> None:
        self.assertEqual(P.automatch.last_end(), 0.0)
        P.history.HISTORY.write_text("{}\n")
        self.assertGreater(P.automatch.last_end(), 0)



if __name__ == "__main__":
    unittest.main()
