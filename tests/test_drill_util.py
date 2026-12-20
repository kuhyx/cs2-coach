"""coach.utildrill: spots from his flashes, HEs and molotovs with the enemies near; sessions; scores; self-test."""
from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from coach import serverdrills
from coach import utildrill as U


def throw(nade: str = "flashbang", side: str = "T", land=(100.0, 0.0, 0.0), enemies=1, hit: float = 0.0,
          vel=(0.0, 0.0, 0.0), place: str | None = "Mid") -> dict:
    return {"nade": nade, "side": side, "place": place, "round": 3, "tick": 100, "air_s": 1.0,
            "from": [1.0, 2.0, 3.0, 45.0, -10.0], "vel": list(vel), "land": list(land),
            "enemies": [[float(i), 0.0, 0.0, 90.0] for i in range(enemies)], "match": {"hit": hit, "team": 0.5}}


MATCHES = [
    {"map": "de_dust2", "throws": [throw(hit=1.0), throw(enemies=2), throw("incgrenade", "CT", enemies=3, hit=12.0),
                                   throw("hegrenade", land=(900.0, 0.0, 0.0)), throw(enemies=0, land=(5000.0, 0.0, 0.0)),
                                   throw("smokegrenade")]},
    {"map": "de_mirage", "throws": [throw(enemies=0)]},   # nothing near: no spots
    {"map": None, "throws": [throw()]},
    {"map": "de_inferno"},
]


class SpotsTest(unittest.TestCase):
    def test_groups_with_enemies_most_repeated_first(self) -> None:
        out = U.spots(MATCHES)
        self.assertEqual(list(out), ["de_dust2"])
        flash, he, molly = out["de_dust2"]
        self.assertEqual((flash["nade"], flash["count"], len(flash["bots"]), flash["match"]), ("flashbang", 2, 2, 0.0))
        self.assertEqual((flash["label"], flash["pos"], flash["ang"], flash["need"], flash["unit"]),
                         ("T flash from Mid", [1.0, 2.0, 3.0], [-10.0, 45.0], 2.0, "s blind"))
        self.assertEqual((he["nade"], he["count"]), ("hegrenade", 1))
        self.assertEqual((molly["nade"], molly["weapon"], molly["match"], molly["match_team"]),
                         ("molotov", "weapon_incgrenade", 12.0, 0.5))
        self.assertEqual(U.spot("de_dust2", [throw() | {"match": None}])["match"], 0.0)

    def test_write_maps_session(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            files = U.write(MATCHES, Path(tmp))
            self.assertEqual([f.name for f in files], ["util_de_dust2.json"])
            self.assertEqual((Path(tmp) / f"{U.CLIENT_CFG}.cfg").read_text(), U.client_cfg())
            self.assertEqual(U.maps(["de_mirage", "de_dust2"], Path(tmp)), ["de_dust2"])
            s = U.session("de_dust2", Path(tmp), per_side=1)
            self.assertEqual((s["laps"], s["tries"]), (0, 2))   # until the clock
            self.assertEqual([(x["side"], x["nade"]) for x in s["spots"]], [("T", "flashbang"), ("CT", "molotov")])
            with mock.patch.object(U.setups, "load_matches", return_value=[]):
                self.assertEqual(U.write(out=Path(tmp)), [])


def row(t: float, first: bool, useful: bool, nade: str = "flashbang", value: float = 1.0, match: float = 0.0) -> dict:
    return {"t": t, "first": first, "useful": useful, "nade": nade, "value": value, "match": match, "hit": value}


class ScoreTest(unittest.TestCase):
    def test_useful_pct_of_first_throws(self) -> None:
        rs = [row(10, True, True, value=3.0), row(11, False, True), row(12, True, False, "hegrenade", 10.0, 20.0),
              row(13, True, True, "molotov", 40.0), row(99, True, True), {"t": 20, "event": "complete"}]
        g = U.score(rs, wins=[(0, 50)])
        self.assertEqual((g["throws"], g["tried"], g["useful"], g["useful_pct"]), (4, 3, 2, 66.7))
        self.assertEqual((g["flash_s"], g["he_dmg"], g["molotov_dmg"], g["beat_match"]), (3.0, 10.0, 40.0, 2))
        self.assertEqual((g["complete"], g["ended"], g["ended_t"]), (True, "complete", 20))
        self.assertEqual((g["laps"], g["cleared"]), (1, 0))
        laps = U.score([row(1, True, True) | {"spot": 1, "lap": 1}, row(2, False, True) | {"spot": 1, "lap": 1, "cleared": True},
                        row(3, False, False) | {"spot": 2, "lap": 2}])
        self.assertEqual((laps["laps"], laps["cleared"]), (2, 1))
        self.assertEqual((g["self_fails"], g["self_blind_first"]), (0, 0.0))
        selfie = U.score([row(1, True, False, value=-3.4) | {"self": 3.7, "self_fail": True},
                          row(2, False, False) | {"self": 2.0, "self_fail": True},          # not a first throw
                          row(3, True, True, "hegrenade", 30.0) | {"self": 5.0}])           # an HE's self is HP
        self.assertEqual((selfie["self_fails"], selfie["self_blind_first"]), (1, 3.7))
        self.assertEqual((g["moving_first"], g["release_speed"]), (0, None))
        rel = U.score([row(1, True, False) | {"release": {"speed": 143.0}}, row(2, True, True) | {"release": {"speed": 4.0}},
                       row(3, False, False) | {"release": {"speed": 250.0}},              # not a first throw
                       row(4, True, False) | {"release": None}, row(5, True, True) | {"release": {}}])  # old rows
        self.assertEqual((rel["moving_first"], rel["release_speed"]), (1, 73.5))
        self.assertEqual(U.score(rs)["tried"], 4)
        empty = U.score([])
        self.assertEqual((empty["useful_pct"], empty["complete"], empty["flash_s"]), (None, False, None))


class SelfTestTest(unittest.TestCase):
    def test_stage_puts_the_replayable_spots_first(self) -> None:
        good = throw("incgrenade", "CT", land=(900.0, 0.0, 0.0), hit=30.0)
        moving = throw("incgrenade", "CT", land=(2000.0, 0.0, 0.0), hit=30.0, vel=(200.0, 0.0, 0.0))
        he = throw("hegrenade", land=(3000.0, 0.0, 0.0), hit=50.0, vel=(200.0, 0.0, 0.0))   # the only HE: staged
        matches = [{"map": U.TEST_MAP, "throws": [throw(), throw(), moving, good, he]}]
        with tempfile.TemporaryDirectory() as src, tempfile.TemporaryDirectory() as tmp:
            real = U.spot_file   # no data file in src: the spots come from the matches
            with mock.patch.object(U, "spot_file", lambda mp, folder=Path(src): real(mp, folder)), \
                    mock.patch.object(U.setups, "load_matches", return_value=matches):
                opts = U.test_stage(Path(tmp), 2)
            staged = json.loads(real(U.TEST_MAP, opts["folder"]).read_text())
            self.assertEqual([s["land"][0] for s in staged], [900.0, 3000.0])
            self.assertEqual(staged[0]["bots"][0][:3], staged[0]["land"])  # a bot in the molotov's fire
            self.assertEqual(staged[1]["bots"][0][:3], staged[1]["land"])  # and one where the HE bursts
            self.assertEqual((opts["tries"], opts["laps"], opts["per_side"]), (2, 2, 2))

    def test_checks(self) -> None:
        base = {"how": "burst", "bots_placed": True, "self_fail": False, "eyes_off": 2.0,
                "release": {"speed": 0.0, "air": False, "duck": False, "pitch": -10.0, "yaw": 45.0}}
        off = {"land": [1.0, 2.0, 3.0], "land_off": {"u": 300.0, "long": -250.0, "left": 160.0, "up": 0.0}}
        good = [{"nade": "flashbang", "useful": True, "hit": 2.0, "spot": 1, "lap": 1, "first": True, "try": 1,
                 "target": False} | base | off,
                {"nade": "flashbang", "useful": False, "hit": 0.0, "how": "gone", "bots_placed": True, "spot": 1, "lap": 1,
                 "self": 3.3, "self_fail": True, "release": base["release"], "eyes_off": 10.0, "try": 2, "target": True,
                 "land_off": off["land_off"] | {"u": 40.0}, "match": 3.0, "need": 2.0},
                {"nade": "flashbang", "useful": True, "hit": 3.0, "spot": 1, "lap": 1, "try": 1, "again": True,
                 "target": False, "match": 3.0, "need": 2.0} | base | off,
                {"nade": "hegrenade", "useful": False, "hit": 12.0, "spot": 1, "lap": 2, "try": 1, "shown": True,
                 "target": True} | base, {"event": "complete"}]
        react = {"start": [-40.0], "saw": [0.9], "turned": [True], "away": [170.0]}   # coach.utilreact
        for r, n, k in zip(good, (3, 4, 0, 1), (react, react, None, None)):
            r |= {"run": n, "react": k, "repeat": True, "rel_off": {"u": 0, "dyaw": 0.0, "dpitch": 0.0},   # coach.utilrepeat
                  "release": base["release"] | {"pos": [0.0, 0.0, 0.0]}, "release_t": 99.0, "t": 100.0,
                  "hud_lines": 1, "hud_result": "USEFUL 2.4 s", "hud_cue": "FIRST THROW COUNTS"}   # coach.utilbig
        bad =[{"nade": "hegrenade", "useful": False, "hit": 0.0, "how": "timeout", "bots_placed": False}]
        self.assertTrue(all(ok for _, ok in U.test_checks(good)))
        self.assertFalse(any(ok for _, ok in U.test_checks(bad)))
        self.assertFalse(any(ok for _, ok in U.test_checks([])))
        eyes = dict(U.test_checks(good[:1] + [good[3] | {"eyes_off": 110.0}]))   # a bot kept its spawn's yaw
        self.assertFalse(eyes["the bots looked where the enemies did"])

    def test_self_fails_ok(self) -> None:
        flash = {"nade": "flashbang", "useful": False, "self": 0.5, "self_fail": True}
        self.assertTrue(U.self_fails_ok([flash, {"nade": "hegrenade", "useful": True, "self": 9.0, "self_fail": False}]))
        self.assertFalse(U.self_fails_ok([flash | {"useful": True}]))                # a self-flash counted useful
        self.assertFalse(U.self_fails_ok([flash | {"self": 0.4}]))                   # under half a second
        self.assertFalse(U.self_fails_ok([flash | {"nade": "hegrenade"}]))           # only a flash
        self.assertFalse(U.self_fails_ok([{"nade": "flashbang", "useful": False}]))  # an old row: no self_fail
        self.assertFalse(U.self_fails_ok([]))

    def test_released(self) -> None:
        rel = {"speed": 143.0, "air": True, "duck": False, "pitch": -5.0, "yaw": 90.0}
        self.assertTrue(U.released([{"release": rel}, {"release": rel | {"air": False}}]))
        self.assertFalse(U.released([{"release": rel}, {"release": {"speed": 3.0}}]))   # no air, duck, angles
        self.assertFalse(U.released([{"release": None}]))                               # no pawn at the throw
        self.assertFalse(U.released([]))

    def test_requeued(self) -> None:
        def r(spot: int, lap: int, first: bool = False, useful: bool = False, cleared: bool = False) -> dict:
            return {"spot": spot, "lap": lap, "first": first, "useful": useful, "cleared": cleared}
        one = [r(1, 1, True, True), r(1, 1, useful=True, cleared=True), r(2, 1, True), r(2, 1, useful=True),
               r(3, 1, True, True), r(3, 1)]
        self.assertTrue(U.requeued(one + [r(2, 2), r(2, 2), r(3, 2), r(3, 2)]))   # the wasted spot 2 first
        self.assertFalse(U.requeued(one + [r(3, 2), r(2, 2)]))                    # wasted spot 2 not first
        self.assertFalse(U.requeued(one + [r(2, 2), r(3, 2), r(1, 2)]))           # cleared spot 1 came back
        self.assertFalse(U.requeued(one + [r(2, 2, first=True), r(3, 2)]))        # counted again
        self.assertFalse(U.requeued(one))                                         # no lap 2
        every = [r(1, 1, True, True), r(1, 1, useful=True, cleared=True)]
        self.assertTrue(U.requeued(every + [r(1, 2)]))                            # all cleared: all again


class ClockTest(unittest.TestCase):
    def test_complete_pays_no_short_minutes_but_in_a_self_test(self) -> None:
        """Review 1797520807: one lap of 5 spots said complete after 2 of 15 minutes, logged verified."""
        def ev(drill: str, end: dict) -> dict:
            e = {"active_min": 3, "need_min": 12.0, "inputs": True, "seen_map": True, "ok_time": False,
                 "ok_shots": True, "verified": False}
            rs = [row(10, True, False) | {"result": "wasted", "session": "s"}, {"t": 20, "session": "s"} | end]
            with mock.patch.object(serverdrills, "rows", return_value=rs):
                serverdrills.evidence(drill, e, "s", [(0.0, 50.0)], "useful_pct")
            return e
        self.assertEqual([ev("util", {"event": "complete"})[k] for k in ("ok_time", "verified")], [False, False])
        self.assertEqual([ev("util", {"event": "complete", "test": True})[k] for k in ("ok_time", "verified")], [True, True])
        self.assertEqual([ev("nades", {"event": "complete"})[k] for k in ("ok_time", "verified")], [True, True])


class MainTest(unittest.TestCase):
    def test_main_prints_the_files(self) -> None:
        out = io.StringIO()
        with mock.patch.object(U, "write", return_value=[Path("/x/util_de_dust2.json")]), redirect_stdout(out):
            U.main()
        self.assertEqual(out.getvalue(), "/x/util_de_dust2.json\n")


if __name__ == "__main__":
    unittest.main()
