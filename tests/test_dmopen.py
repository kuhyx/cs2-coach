"""coach.dmopen: each DM kill goes to the gun in his hands and to the first shot that opened
its fight; under "tap" only kills opened still or counter-strafed count (review 1797520982)."""
from __future__ import annotations

import gzip
import tempfile
import unittest
from pathlib import Path

from coach import dmcounter, dmdrill, dmopen

A = {"mode": "deathmatch"}


def s(t: float, kills: int | None, hs: int | None = 0, gun: str | None = "weapon_ak47", me: bool = True,
      mode: str = "deathmatch") -> dict:
    return {"t": t, "mode": mode, "me": me, "kills": kills, "rhs": hs, "gun": gun}


class GunKillsTest(unittest.TestCase):
    def test_kills_go_to_the_gun_in_his_hands(self) -> None:
        ss = [s(0, 0), s(1, 1, 1), s(2, 3, 1, "weapon_glock"), s(3, 3, None), s(4, 4, None, None),
              s(5, 9, 5, me=False), s(6, 10, 0, mode="casual"), s(7, None), s(8, 2, 0), s(9, 3, 0)]
        self.assertEqual(dmopen.gun_kills(A, ss),  # no first shot logged: nothing judged
                         {"weapon_ak47": [3, 1, {"?": 3}], "weapon_glock": [2, 0, {"?": 2}]})
        self.assertIs(dmdrill.gun_kills, dmopen.gun_kills)
        shots = [(0.5, "still"), (1.5, "moving"), (8.5, "counter")]
        self.assertEqual(dmopen.gun_kills(A, ss, shots),  # the kill at 4 s: 2.5 s after its last first shot
                         {"weapon_ak47": [3, 1, {"still": 1, "none": 1, "counter": 1}], "weapon_glock": [2, 0, {"moving": 2}]})

    def test_a_post_with_no_gun_takes_his_last_gun_within_2_s(self) -> None:  # review 1797522104
        ss = [s(0, 0), s(1.5, 1, 1, None),                       # his gun 1.5 s before: the AK
              s(2, 1, me=False, gun="weapon_awp"), s(2.5, 1),    # a spectated player's gun is not his
              s(3, 1, gun="weapon_glock"), s(5.1, 2, gun=None),  # 2.1 s after his last gun: "?"
              s(6, 2, gun="weapon_m4a1"), s(6.5, 2, gun=""), s(8, 3, gun=None)]
        self.assertEqual(dmopen.GUN_RECALL_S, 2.0)
        self.assertEqual(dmopen.gun_kills(A, ss),
                         {"weapon_ak47": [1, 1, {"?": 1}], "?": [1, 0, {"?": 1}], "weapon_m4a1": [1, 0, {"?": 1}]})

    def test_the_opening_of_a_long_fight_is_its_first_shot(self) -> None:
        shots = [(1.0, "release"), (10.0, "counter"), (20.0, "moving")]
        clicks = [(1.0, "b+", "1"), (1.1, "b-", "1"), (1.4, "b+", "1"), (1.5, "b-", "1"),  # taps from 1 s
                  (1.8, "b+", "1"), (1.9, "b-", "1"), (2.2, "b+", "1"), (2.3, "b-", "1"),
                  (2.5, "b+", "2"), (2.6, "b-", "2"),                                    # a right click
                  (10.0, "b+", "1"), (10.6, "b-", "1"),                                  # one burst at 10 s
                  (20.0, "b+", "1")]                                                     # held to the end
        held = dmopen.spans(clicks)
        self.assertEqual(held[0], (1.0, 1.1))
        self.assertEqual(held[-2:], [(10.0, 10.6), (20.0, None)])
        downs = [d for d, _ in held]
        def at(t: float) -> str:
            return dmopen.opening(t, shots, [t for t, _ in shots], held, downs)
        self.assertEqual(at(0.5), "none")       # before any first shot
        self.assertEqual(at(2.6), "release")    # 1.6 s after it, still tapping 0.3 s before
        self.assertEqual(at(3.9), "release")    # the taps ended 1.6 s before: the longer look-back
        self.assertEqual(at(4.9), "none")       # ...2.6 s before: too long ago
        self.assertEqual(at(11.4), "counter")   # within OPENING_S of its first shot
        self.assertEqual(at(12.2), "counter")   # 1.6 s after the burst
        self.assertEqual(at(13.2), "none")
        self.assertEqual(at(24.0), "moving")    # still spraying
        self.assertEqual(dmopen.opening(5.0, [], [], held, downs), "?")
        self.assertEqual(dmopen.spans([(1.0, "b-", "1")]), [])  # a release with no press seen

    def test_tap_counts_only_still_and_counter_openings(self) -> None:
        own = [[6, 0, {"still": 1, "counter": 1, "release": 2, "moving": 1, "?": 1}], [2, 0, {"none": 1, "moving": 1}]]
        self.assertEqual(dmopen.counted(own), 3)
        self.assertEqual(dmopen.lost(own), {"moving first shot": 2, "let go, no counter-tap": 2})  # "none": not lost
        self.assertEqual(dmopen.lost([[1, 0, {"counter": 1}]]), {})


class LookBackTest(unittest.TestCase):  # a late kill post (review 1798639876)
    SHOTS = [(10.0, "counter")]
    TAPS = [(10.0, "b+", "1"), (10.1, "b-", "1"), (10.4, "b+", "1"), (10.5, "b-", "1")]

    def at(self, t: float, clicks: list, cuts: tuple = ()) -> str:
        held = dmopen.spans(clicks)
        return dmopen.opening(t, self.SHOTS, [10.0], held, [d for d, _ in held], cuts)

    def test_his_last_chain_up_to_2_5_s_back(self) -> None:
        self.assertEqual(self.at(13.0, self.TAPS), "counter")
        self.assertEqual(self.at(13.1, self.TAPS), "none")
        self.assertEqual(self.at(12.5, []), "none")                    # no click logged: no chain

    def test_not_past_another_kill_or_death(self) -> None:
        self.assertEqual(self.at(12.5, self.TAPS, (9.0, 12.5)), "counter")  # before the chain, this post
        self.assertEqual(self.at(12.5, self.TAPS, (10.3,)), "none")
        self.assertEqual(self.at(12.5, self.TAPS, (11.0,)), "none")

    def test_not_past_a_later_click_that_was_no_first_shot(self) -> None:  # dead, or a knife swing
        self.assertEqual(self.at(13.0, self.TAPS + [(11.2, "b+", "1"), (11.3, "b-", "1")]), "none")

    def test_the_kill_and_death_posts_cut_it(self) -> None:
        def post(t: float, kills: int, deaths: int = 0) -> dict:
            return s(t, kills) | {"deaths": deaths}
        for ss, how in (([post(9, 0), post(12.3, 1)], {"counter": 1}),
                        ([post(9, 0), post(11, 1), post(12.3, 2)], {"counter": 1, "none": 1}),
                        ([post(9, 0), post(11, 0, 1), post(12.3, 1, 1)], {"none": 1})):
            self.assertEqual(dmopen.gun_kills(A, ss, self.SHOTS, self.TAPS)["weapon_ak47"][2], how)

    def test_keep_and_line(self) -> None:
        own = [[3, 0, {"counter": 1, "none": 2}]]
        self.assertEqual(dmopen.keep([[1, 0, {"counter": 1}]], 1, 1.0, 1.0, []), {})
        self.assertEqual(dmopen.keep(own, 1, None, None, []), {"unmatched": 2})
        self.assertEqual(dmopen.line({"unmatched": 2}), "; 2 not matched")
        self.assertEqual(dmopen.line({}), "")
        broke = [{"what": dmcounter.COUNTER_CHECK, "ok": False}]  # the upper end is held by the gate too
        self.assertEqual(dmopen.keep(own, 20, 1.5, 24.9, broke), {"unmatched": 2, "score_range": [24.9, 24.9]})


class JudgeTest(unittest.TestCase):
    def test_judge_scores_only_stopped_openings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "in.csv.gz"
            with gzip.open(log, "wt") as f:  # a release 100 ms after a run (still sliding: moving), a counter-strafe, a still shot
                f.write("# anchor unix=100.000 xtime=0\n0,k+,a,,\n300,k-,a,,\n400,b+,1,,\n450,b-,1,,\n"
                        "3000,k+,a,,\n3300,k-,a,,\n3310,k+,d,,\n3380,k-,d,,\n3450,b+,1,,\n3500,b-,1,,\n"
                        "6000,b+,1,,\n6050,b-,1,,\n")
            clicks = [(100.4, "b+", "1"), (100.45, "b-", "1"), (103.45, "b+", "1"), (103.5, "b-", "1"),
                      (106.0, "b+", "1"), (106.05, "b-", "1")]
            ss = [s(100.0, 0), s(100.6, 1), s(103.7, 2), s(106.3, 3), s(109.0, 4)]  # the last: no shot near it
            out = dmdrill.judge(A, ss, [log], clicks, [(100.0, 110.0)], 600.0, Path(tmp), Path(tmp))
        r = out["rules"]
        self.assertEqual((r["kills"], r["counted"], out["score"], r["raw_10min"]), (4, 2, 2.0, 4.0))
        self.assertEqual((r["lost"], r["unmatched"], r["score_range"]), ({"moving first shot": 1}, 1, [2.0, 3.0]))
        self.assertEqual(r["unmatched_pct"], 25.0)
        self.assertTrue(dmdrill.report(r).endswith("lost 1 to: moving first shot 1; score 2.0, up to 3.0 with 1 not matched; "
                                                    "kills (headshots) by mouse1 hold: taps 3 (0), bursts 0 (0), sprays 0 (0), 1 not matched; "
                                                    "by opening and hold: still + tap 1 (0), counter + tap 1 (0), moving + tap 1 (0); "
                                                    "moving first shots W/S 0.0 %, A/D 33.3 %; "  # 25 % not matched: no kill rates
                                                    "median stop to shot 85 ms (counter 70, release 100); first shots on the move: 0 with a key held, "
                                                    "early (stopping, still too fast): 0 after a tap; 1 after letting go, median 100 ms"))
