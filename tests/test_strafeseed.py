"""coach.matchmoving and coach.strafeseed: his match moving shots kept with place and view, grouped
into strafe drill spots that start at weight 3."""
from __future__ import annotations

import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

import pandas as pd

from coach import matchmoving, strafedrill, strafeseed as ss

FWD = [1.0, 0.0, 0.0]


def match(shots: list[dict], mp: str = "de_mirage") -> dict:
    return {"map": mp, "moving_at": shots}


def shot(x: float, y: float = 0.0, fwd: list[float] = FWD, gun: str = "weapon_ak47") -> dict:
    return {"pos": [x, y, 0.0], "fwd": fwd, "gun": gun}


def fire(x: object = 1.04, yaw: float = 90.0, pitch: float = 30.0) -> dict:
    return {"user_X": x, "user_Y": 2.0, "user_Z": 3.0, "user_yaw": yaw, "user_pitch": pitch, "weapon": "weapon_ak47"}


class MovingRowsTest(unittest.TestCase):
    def test_place_and_view(self) -> None:
        got = matchmoving.rows(pd.DataFrame([fire(), fire(None), fire(float("nan"))]))
        self.assertEqual(got, [{"pos": [1.0, 2.0, 3.0], "fwd": [0.0, 0.866, -0.5], "gun": "weapon_ak47"}])
        self.assertEqual(ss.spot(got * 3, "de_mirage")["me"]["ang"], [30.0, 90.0])  # down is positive, as the demo has it

    def test_no_shot_or_no_columns(self) -> None:
        self.assertEqual(matchmoving.rows(pd.DataFrame(columns=["weapon"])), [])
        self.assertEqual(matchmoving.rows(pd.DataFrame([{"weapon": "weapon_ak47"}])), [])


class GroupTest(unittest.TestCase):
    def test_shots_filter(self) -> None:
        matches = [match([shot(0), {"pos": [1, 2]}]), match([shot(1)], "de_dust2"), match([shot(2)]),
                   {"map": "de_mirage"}, {}]  # a report from before "moving_at"
        self.assertEqual([s["pos"][0] for s in ss.shots("de_mirage", matches)], [0, 2])

    def test_groups(self) -> None:
        pts = [shot(x) for x in (0, 50, 100, 1000, 1050, 1100, 1150, 3000, 3050, 5000)]
        g = ss.groups(pts)
        self.assertEqual([len(x) for x in g], [4, 3])       # 3000/3050: two, under MIN_SHOTS
        many = [shot(x) for k in range(4) for x in (k * 1000, k * 1000 + 10, k * 1000 + 20)]
        self.assertEqual(len(ss.groups(many)), ss.PER_MAP)
        self.assertEqual(ss.groups([]), [])

    def test_deg(self) -> None:
        self.assertAlmostEqual(ss._deg([1, 0, 0], [0, 1, 0]), 90.0)
        self.assertEqual(ss._deg([0, 0, 0], [1, 0, 0]), 90.0)

    def test_spot(self) -> None:
        g = [shot(0, fwd=[0.0, 1.0, 0.0], gun="weapon_awp"), shot(10, fwd=[0.0, 0.0, -1.0], gun="weapon_awp"),
             shot(20, fwd=[0.0, 0.99, -0.1], gun="weapon_awp")]
        s = ss.spot(g, "de_mirage")
        self.assertEqual((s["seed"], s["me"]["ang"], s["weight"]), ([0.0, 0.0, 0.0], [-0.0, 90.0], ss.WEIGHT))
        self.assertEqual(s["me"]["weapon"], ss.FALLBACK_GUN)  # an AWP is no strafe gun
        self.assertNotIn("pos", s["killer"])
        g2 = [shot(0, gun="m4a1_silencer"), shot(1, gun="weapon_m4a1_silencer"), shot(2)]
        self.assertEqual(ss.spot(g2, "de_mirage")["me"]["weapon"], "weapon_m4a1_silencer")

    def test_won(self) -> None:
        rows = [{"drill": "strafe", "rows": [{"map": "de_mirage", "clean": True, "seed": [1, 2, 3]},
                                             {"map": "de_mirage", "clean": False, "seed": [4, 5, 6]},
                                             {"map": "de_mirage", "clean": True},
                                             {"map": "de_dust2", "clean": True, "seed": [7, 8, 9]}]},
                {"drill": "strafe"}, {"drill": "dm"}]
        self.assertEqual(ss.won("de_mirage", rows), [[1, 2, 3]])


class SeedsTest(unittest.TestCase):
    def setUp(self) -> None:
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.tmp = Path(d.name)
        self.hist = self.tmp / "history.jsonl"
        self.matches: list[dict] = []
        out = self.tmp / "strafe"
        out.mkdir()
        for p in (mock.patch("coach.history.HISTORY", self.hist), mock.patch.object(strafedrill, "OUT", out),
                  mock.patch("coach.setups.load_matches", lambda: self.matches),
                  mock.patch("coach.strafelevel.start", return_value=300)):
            p.start()
            self.addCleanup(p.stop)
        self.out = out

    def write(self, rows: list[dict]) -> None:
        self.hist.write_text("".join(json.dumps(r) + "\n" for r in rows))

    def test_seeds_weights(self) -> None:
        win = {"drill": "strafe", "rows": [{"map": "de_mirage", "clean": True, "seed": [1000.0, 0.0, 0.0]}]}
        self.matches = [match([shot(x) for x in (0, 10, 20, 1000)]), match([shot(x) for x in (1010, 1020, 1030)])]
        self.write([win])
        got = ss.seeds("de_mirage")
        self.assertEqual([(s["seed"][0], s["weight"]) for s in got], [(1000.0, 1.0), (0.0, ss.WEIGHT)])
        self.assertEqual(got[0]["label"], "Match ×4")
        self.assertEqual([s["weight"] for s in ss.seeds("de_mirage", self.tmp / "none.jsonl")], [ss.WEIGHT] * 2)

    def test_maps_and_session(self) -> None:
        self.assertEqual(ss.maps(["de_mirage", "de_inferno"], self.out), [])
        self.matches = [match([shot(x) for x in (0, 10, 20)], "de_inferno")]
        strafedrill.spot_file("de_dust2", self.out).write_text(json.dumps([{"map": "de_dust2"}]))
        self.assertEqual(ss.maps(["de_mirage", "de_inferno", "de_dust2"], self.out), ["de_inferno", "de_dust2"])
        other = self.tmp / "other"
        self.assertEqual(ss.maps(["de_inferno"], other), [])
        self.assertEqual(len(ss.session("de_inferno", self.out)["spots"]), 1)
        with mock.patch("coach.strafekinds.unlocked", return_value=False), mock.patch("coach.strafegoal.target", return_value=15):  # no W block
            self.assertEqual(ss.session("de_dust2", self.out, 2),
                             {"laps": 2, "spots": [{"map": "de_dust2"}], "w_block": False, "counter_target": 15, "click_level": 300,
                              "day": date.today().isoformat()})
        self.assertEqual(ss.session("de_dust2", self.out, counter_target=20)["counter_target"], 20)
        self.assertEqual(ss.session("de_dust2", self.out, click_level=200)["click_level"], 200)
        self.assertTrue(ss.session("de_dust2", self.out, w_block=True)["w_block"])
        self.assertEqual(ss.session("de_inferno", other)["spots"], [])
        self.assertEqual(ss.session("de_inferno", other)["counter_target"], 0)  # not the real drill: no target
        self.assertEqual(ss.session("de_inferno", other)["click_level"], 0)
        self.assertEqual(ss.session("de_inferno", other)["day"], "")  # no day: no opening kept
        strafedrill.spot_file("de_inferno", other.mkdir() or other).write_text("[]")
        self.assertEqual(ss.session("de_inferno", other)["spots"], [])
        self.assertEqual(ss.session("de_inferno", other)["counter_target"], 0)  # not the real drill: no target


class SelfTestTest(unittest.TestCase):
    def test_stage(self) -> None:
        def spot(label: str, dist: float, killer: dict, frames: list) -> dict:
            return {"map": strafedrill.TEST_MAP, "label": label, "dist": dist, "limit": 73.1, "killer": killer,
                    "killer_frames": frames, "me": {"pos": [0.0, 0.0, 0.0], "ang": [0.0, 0.0], "weapon": "weapon_ak47"}}

        for staged, ang in (([spot("A", 100, {"pos": [9, 9, 9]}, []), spot("B", 500, {"pos": [0.0, 100.0, -100.0]}, [])],
                             [45.0, 90.0]),
                            ([spot("C", 500, {}, [[1.0, -100.0, 0.0, 0.0, 0, 0]])], [-0.0, 180.0])):
            with tempfile.TemporaryDirectory() as d:
                def stage(t: Path, n: int) -> dict:
                    (t / "strafe").mkdir()
                    strafedrill.spot_file(strafedrill.TEST_MAP, t / "strafe").write_text(json.dumps(staged))
                    return {"folder": t / "strafe", "laps": 4}

                with mock.patch.object(strafedrill, "test_stage", stage):
                    opts = ss.test_stage(Path(d), 3)
                self.assertEqual(opts["counter_target"], 99)  # coach.strafegoal: never reached, its laps end it
                self.assertTrue(opts["day"].startswith("test "))  # never his opening.json
                got = json.loads(strafedrill.spot_file(strafedrill.TEST_MAP, opts["folder"]).read_text())
            seed = got[-1]
            self.assertEqual(len(got), len(staged) + 2)  # the seed, last, and a peeks spot
            self.assertEqual((seed["seed"], seed["weight"], seed["me"]["ang"]), ([0.0, 0.0, 0.0], ss.WEIGHT, ang))
            self.assertNotIn("pos", seed["killer"])
            self.assertEqual(opts["laps"], ss.TEST_LAPS)  # 5: in 4 the A-D half ran out before the unseen reps (e2e 1797949961)
            self.assertEqual(seed["label"], "Seed")

    def test_checks(self) -> None:
        last = lambda reps: ss.test_checks(reps)[-1][1]
        self.assertEqual(len(ss.test_checks([])), len(strafedrill.test_checks([])) + 32)  # EARLY during the stop (coach.strafeearly), the wide bot (coach.strafewide), the tap spot open in front (coach.strafetaps), the opening once a day (coach.strafeopening), the counter key's release (coach.strafehold), the two clicks before a tap rep, the shown times' 2, the walk-in bot's cover and the hit through a wall, the tap reps that come back (coach.strafetaps), the tap bot never near (coach.strafetaps), the peeks spot's check, the HUD's, the late tap's 2, the follow-up's 2, the unseen park, the blocked reps, the tick's, the still wait, the COUNTER target, the click level, the hit reps, the spray's 2, the tap opening's 2, the seed's, the bot off the crosshair, the tap reps' gun
        self.assertFalse(last([]))
        self.assertTrue(last([{"seed": [1, 2, 3], "weight": 3.0, "dist": 400}, {"seed": [1, 2, 3], "dist": 380}]))
        self.assertFalse(last([{"seed": [1, 2, 3], "weight": 1.0, "dist": 400}]))
        self.assertFalse(last([{"seed": [1, 2, 3], "weight": 3.0, "dist": 0}]))


if __name__ == "__main__":
    unittest.main()
