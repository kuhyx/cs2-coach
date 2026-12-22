"""coach.dmspots and coach.strafeseed: his DM moving shots logged with place and view, grouped
into strafe drill spots that start at weight 3; session_math.gsi_sample's position."""
from __future__ import annotations

import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from coach import dmspots, session_math, strafedrill, strafeseed as ss

A = {"drill": "dm", "map": "de_mirage"}
FWD = [1.0, 0.0, 0.0]


def sample(t: float, **kw: object) -> dict:
    return {"t": t, "me": True, "map": "de_mirage", "pos": [0.0, 0.0, 0.0], "fwd": FWD,
            "gun": "weapon_ak47", **kw}


def dm_row(shots: list[dict], started: float | None = None) -> dict:
    return {"drill": "dm", "started": time.time() if started is None else started,
            "evidence": {"moving_at": shots}}


def shot(x: float, y: float = 0.0, fwd: list[float] = FWD, gun: str = "weapon_ak47", mp: str = "de_mirage") -> dict:
    return {"t": 1.0, "map": mp, "pos": [x, y, 0.0], "fwd": fwd, "gun": gun, "class": "moving"}


class GsiPositionTest(unittest.TestCase):
    def test_xyz(self) -> None:
        self.assertEqual(session_math._xyz("1.26, -2.5, 3", 1), [1.3, -2.5, 3.0])
        self.assertIsNone(session_math._xyz("1, x, 3", 0))
        self.assertIsNone(session_math._xyz("1, 2", 0))
        self.assertIsNone(session_math._xyz(None, 0))

    def test_sample_pos_fwd(self) -> None:
        s = session_math.gsi_sample({"player": {"position": "10.4, 20.6, -3.2", "forward": "0.70711, 0.70711, 0.0"}})
        self.assertEqual((s["pos"], s["fwd"]), ([10.0, 21.0, -3.0], [0.707, 0.707, 0.0]))
        self.assertNotIn("pos", session_math.gsi_sample({"player": {}}))


class MovingAtTest(unittest.TestCase):
    def test_classes_and_nearest(self) -> None:
        samples = [sample(10.0), sample(11.0, pos=[5.0, 5.0, 5.0]), sample(10.5, me=False),
                   sample(10.6, pos=None), sample(12.0, map="de_dust2")]
        shots = [(10.2, "moving"), (10.8, "release"), (10.9, "counter"), (13.5, "moving")]
        out = dmspots.moving_at(A, shots, sorted(samples, key=lambda s: s["t"]))
        self.assertEqual([(o["t"], o["pos"], o["class"]) for o in out],
                         [(10.2, [0.0, 0.0, 0.0], "moving"), (10.8, [5.0, 5.0, 5.0], "release")])
        self.assertEqual(out[0]["map"], "de_mirage")

    def test_no_sample(self) -> None:
        self.assertEqual(dmspots.moving_at(A, [(1.0, "moving")], []), [])


class GroupTest(unittest.TestCase):
    def test_shots_filter(self) -> None:
        now = time.time()
        rows = [dm_row([shot(0), shot(0, mp="de_dust2"), {"map": "de_mirage", "pos": [1, 2]}]),
                dm_row([shot(1)], started=now - 31 * 86400), {"drill": "strafe"}, {"drill": "dm"}]
        self.assertEqual(len(ss.shots("de_mirage", rows, now)), 1)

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
        out = self.tmp / "strafe"
        out.mkdir()
        for p in (mock.patch("coach.history.HISTORY", self.hist), mock.patch.object(strafedrill, "OUT", out)):
            p.start()
            self.addCleanup(p.stop)
        self.out = out

    def write(self, rows: list[dict]) -> None:
        self.hist.write_text("".join(json.dumps(r) + "\n" for r in rows))

    def test_seeds_weights(self) -> None:
        win = {"drill": "strafe", "rows": [{"map": "de_mirage", "clean": True, "seed": [1000.0, 0.0, 0.0]}]}
        self.write([dm_row([shot(x) for x in (0, 10, 20, 1000, 1010, 1020, 1030)]), win])
        got = ss.seeds("de_mirage")
        self.assertEqual([(s["seed"][0], s["weight"]) for s in got], [(1000.0, 1.0), (0.0, ss.WEIGHT)])
        self.assertEqual(ss.seeds("de_mirage", self.hist, time.time() + 40 * 86400), [])

    def test_maps_and_session(self) -> None:
        self.assertEqual(ss.maps(["de_mirage", "de_inferno"], self.out), [])
        self.write([dm_row([shot(x, mp="de_inferno") for x in (0, 10, 20)])])
        strafedrill.spot_file("de_dust2", self.out).write_text(json.dumps([{"map": "de_dust2"}]))
        self.assertEqual(ss.maps(["de_mirage", "de_inferno", "de_dust2"], self.out), ["de_inferno", "de_dust2"])
        other = self.tmp / "other"
        self.assertEqual(ss.maps(["de_inferno"], other), [])
        self.assertEqual(len(ss.session("de_inferno", self.out)["spots"]), 1)
        with mock.patch("coach.strafekinds.unlocked", return_value=False), mock.patch("coach.strafegoal.target", return_value=15):  # no W block
            self.assertEqual(ss.session("de_dust2", self.out, 2),
                             {"laps": 2, "spots": [{"map": "de_dust2"}], "w_block": False, "counter_target": 15})
        self.assertEqual(ss.session("de_dust2", self.out, counter_target=20)["counter_target"], 20)
        self.assertTrue(ss.session("de_dust2", self.out, w_block=True)["w_block"])
        self.assertEqual(ss.session("de_inferno", other)["spots"], [])
        self.assertEqual(ss.session("de_inferno", other)["counter_target"], 0)  # not the real drill: no target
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
                got = json.loads(strafedrill.spot_file(strafedrill.TEST_MAP, opts["folder"]).read_text())
            seed = got[-1]
            self.assertEqual(len(got), len(staged) + 2)  # the seed, last, and a peeks spot
            self.assertEqual((seed["seed"], seed["weight"], seed["me"]["ang"]), ([0.0, 0.0, 0.0], ss.WEIGHT, ang))
            self.assertNotIn("pos", seed["killer"])
            self.assertEqual(opts["laps"], ss.TEST_LAPS)  # 5: in 4 the A-D half ran out before the unseen reps (e2e 1797949961)
            self.assertIn(staged[-1]["label"], seed["label"])

    def test_checks(self) -> None:
        last = lambda reps: ss.test_checks(reps)[-1][1]
        self.assertEqual(len(ss.test_checks([])), len(strafedrill.test_checks([])) + 15)  # the peeks spot's check, the HUD's, the late tap's, the follow-up's 2, the unseen park, the blocked reps, the tick's, the still wait, the COUNTER target, the hit reps, the spray's 2, the tap opening, the seed's
        self.assertFalse(last([]))
        self.assertTrue(last([{"seed": [1, 2, 3], "weight": 3.0, "dist": 400}, {"seed": [1, 2, 3], "dist": 380}]))
        self.assertFalse(last([{"seed": [1, 2, 3], "weight": 1.0, "dist": 400}]))
        self.assertFalse(last([{"seed": [1, 2, 3], "weight": 3.0, "dist": 0}]))


if __name__ == "__main__":
    unittest.main()
