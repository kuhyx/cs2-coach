"""coach.dmdrill: his guns and rule from his matches; an official deathmatch judged from GSI
samples and the input log."""
from __future__ import annotations

import gzip
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import pytest

from coach import dmdrill as dm
from tests.test_xhairreplay import duel

MATCH = {"map": "de_dust2", "kill_weapons": {"ak47": 3, "awp": 9, "hegrenade": 1}, "first_shot_weapons": {"glock": 5, "deagle": 1, "mp9": 1},
         "moving_first_shots_pct": 42.9, "hs_pct": 66.7}
A = {"mode": "deathmatch"}


def s(t: float, kills: int | None, hs: int | None = 0, gun: str | None = "weapon_ak47", me: bool = True,
      mode: str = "deathmatch") -> dict:
    return {"t": t, "mode": mode, "me": me, "kills": kills, "rhs": hs, "gun": gun}


class SetupTest(unittest.TestCase):
    def test_guns_and_rule(self) -> None:
        self.assertEqual(dm.guns([MATCH]), ["weapon_glock", "weapon_ak47", "weapon_deagle"])
        self.assertEqual(dm.guns([{"lost_duels": [duel(), {}]}]), ["weapon_m4a1_silencer"])
        self.assertEqual(dm.guns([]), ["weapon_ak47"])
        self.assertEqual(dm.rule([MATCH]), ("tap", {"moving_first_shots_pct": 42.9, "hs_pct": 66.7, "gap_tap": 1.86, "gap_hs": -0.67}))
        self.assertEqual(dm.rule([{"hs_pct": 20.0}])[0], "hs")
        self.assertEqual(dm.rule([{"hs_pct": 20.0, "moving_first_shots_pct": 15.0}])[0], "hs")
        self.assertEqual(dm.rule([])[0], "tap")

    def test_write_and_load(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(dm.setups, "load_matches", return_value=[]):
            out = Path(tmp)
            self.assertEqual(dm.write(None, out), [])
            self.assertEqual(dm.load(out), {"guns": ["weapon_ak47"], "rule": "tap", "why": dm.rule([])[1]})
            self.assertEqual(dm.write([MATCH], out), [out / "dm.json"])
            self.assertEqual(dm.load(out)["guns"], ["weapon_glock", "weapon_ak47", "weapon_deagle"])
            (out / "dm.json").write_text("{")
            self.assertEqual(dm.load(out)["rule"], "tap")
            with mock.patch.object(dm, "OUT", out / "none"):
                self.assertEqual(dm.load()["guns"], ["weapon_ak47"])

    def test_main_prints_files(self) -> None:
        with mock.patch.object(dm, "write", return_value=[Path("/x/a.json")]), mock.patch("builtins.print") as pr:
            dm.main()
        pr.assert_called_once_with(Path("/x/a.json"))


class JudgeTest(unittest.TestCase):
    def test_gun_kills_go_to_the_gun_in_his_hands(self) -> None:
        ss = [s(0, 0), s(1, 1, 1), s(2, 3, 1, "weapon_glock"), s(3, 3, None), s(4, 4, None, None),
              s(5, 9, 5, me=False), s(6, 10, 0, mode="casual"), s(7, None), s(8, 2, 0), s(9, 3, 0)]
        self.assertEqual(dm.gun_kills(A, ss), {"weapon_ak47": [2, 1, 0], "weapon_glock": [2, 0, 0], "?": [1, 0, 0]})
        shots = [(0.5, "still"), (1.5, "moving"), (8.5, "counter")]  # each kill: the last first shot before it
        self.assertEqual(dm.gun_kills(A, ss, shots), {"weapon_ak47": [2, 1, 0], "weapon_glock": [2, 0, 2], "?": [1, 0, 1]})

    def test_bursts_count_long_holds_of_guns_that_fire_while_held(self) -> None:
        clicks = [(1.0, "b+", "1"), (1.2, "b-", "1"),            # AK, a tap
                  (2.0, "b+", "1"), (2.6, "b-", "1"),            # AK, a spray
                  (3.0, "b+", "2"), (3.1, "b-", "2"),            # right click: not a burst
                  (3.5, "b-", "1"),                              # release with no press seen
                  (5.0, "b+", "1"), (6.0, "b-", "1")]            # deagle held: one shot
        ss = [s(0.5, 0), s(4.0, 0, gun=None), s(4.5, 0, gun="weapon_deagle")]
        self.assertEqual(dm.bursts(clicks, ss), (2, 1))
        self.assertEqual(dm.bursts([(0.1, "b+", "1"), (0.9, "b-", "1")], ss), (1, 1))  # before any post: counted

    def judge(self, setup: dict | None, ss: list[dict], clicks: list, on_map_s: float = 600.0,
              moving: float | None = 30.0, shots: list | None = None, counter: float | None = None,
              past: list | None = None) -> dict:
        with tempfile.TemporaryDirectory() as tmp:
            if setup:
                (Path(tmp) / "dm.json").write_text(json.dumps(setup))
            first = None if moving is None else {"first_shots": 20, "moving_pct": moving, "counter_of_moving_stops_pct": counter}
            def window(logs: list, wins: list, out: list) -> dict | None:
                out += shots or []
                return first
            with mock.patch.object(dm, "analyze_log_window", side_effect=window) as an:
                out = dm.judge(A, ss, [Path("x.csv.gz")], clicks, [(0, 600)], on_map_s, Path(tmp), Path(tmp), past)
            an.assert_called_once_with([Path("x.csv.gz")], [(0, 600)], shots or [])
        return out

    def test_tap_rule(self) -> None:
        ss = [s(0, 0), s(1, 8, 2), s(2, 10, 2, "weapon_knife")]
        out = self.judge(None, ss, [(1.0, "b+", "1"), (1.2, "b-", "1")])
        r = out["rules"]
        self.assertEqual((out["score"], out["ask_score"]), (8.0, False))
        self.assertEqual((r["rule"], r["kills"], r["counted"], r["by_gun"]), ("tap", 10, 8, {"weapon_ak47": 8, "weapon_knife": 2}))
        self.assertEqual([(c["what"], c["value"], c["ok"]) for c in r["checks"]][:-1],
                         [("your guns (% of kills)", 80.0, True), ("bursts past 5 bullets (%)", 0.0, True),
                          ("first shots on the move (%)", 30.0, False),
                          ("counter-strafed stops (% of stops from movement)", None, None)])
        self.assertEqual((r["first_shots"], r["bursts"], r["kept"]), (20, 1, False))
        self.assertIn("rule tap, 8/10 kills counted: your guns (% of kills) 80.0 (kept, >= 80.0)", dm.report(r))
        self.assertIn("first shots on the move (%) 30.0 (BROKE, <= 15.0)", dm.report(r))
        self.assertEqual((r["raw_10min"], r["lost"]), (10.0, {"weapon_knife": 2}))
        self.assertTrue(dm.report(r).endswith("; raw 10.0/10min; lost 2 to: knife 2"))

    def test_tap_counts_only_kills_opened_from_a_stop(self) -> None:
        ss = [s(0, 0), s(1, 2), s(3, 3), s(5, 4), s(6, 5, gun="weapon_knife")]
        out = self.judge(None, ss, [], shots=[(0.6, "moving"), (2.5, "counter"), (4.0, "moving"), (5.5, "moving")])
        r = out["rules"]
        self.assertEqual((r["kills"], r["counted"], out["score"]), (5, 1, 1.0))
        self.assertEqual(r["lost"], {"weapon_knife": 1, "moving first shot": 3})  # the knife kill is lost once
        self.assertIn("lost 4 to: knife 1, moving first shot 3", dm.report(r))
        self.assertEqual(r["checks"][2]["what"], "first shots on the move (%)")  # still the rule's gate
        self.assertNotIn("recent", r)  # 4 first shots: too few for the live warning

    def test_counter_strafed_stops_are_info_until_three_sessions_kept_moving(self) -> None:
        def dm_(ok: bool | None, drill: str = "dm", verified: bool = True) -> dict:
            return {"drill": drill, "evidence": {"verified": verified, "rules": {"checks": [
                {"what": "your guns (% of kills)", "ok": True}, {"what": dm.MOVING_CHECK, "ok": ok}]}}}
        stage1 = [dm_(True), dm_(True), dm_(False), dm_(True), dm_(None), dm_(True), dm_(True, "strafe"),
                  dm_(True, verified=False), {"drill": "dm"}]
        self.assertFalse(dm.counter_hard(stage1))  # 2 in a row; unmeasured, other drills, unverified: skipped
        self.assertTrue(dm.counter_hard([*stage1, dm_(True), dm_(False)]))  # 3 in a row once: hard from then on
        ss = [s(0, 0), s(1, 4)]
        r = self.judge(None, ss, [], moving=10.0, counter=13.5, past=stage1)["rules"]
        c = r["checks"][3]
        self.assertEqual((c["what"], c["value"], c["limit"], c["ok"], c["info"]),
                         ("counter-strafed stops (% of stops from movement)", 13.5, 30.0, False, True))
        self.assertTrue(r["kept"])  # informational: not part of the rule yet
        self.assertIn("counter-strafed stops (% of stops from movement) 13.5 (info, target >= 30.0)", dm.report(r))
        r = self.judge(None, ss, [], moving=10.0, counter=13.5, past=[*stage1, dm_(True)])["rules"]
        self.assertNotIn("info", r["checks"][3])
        self.assertFalse(r["kept"])  # stage 2: a hard check
        self.assertIn("(% of stops from movement) 13.5 (BROKE, >= 30.0)", dm.report(r))
        self.assertTrue(self.judge(None, ss, [], moving=10.0, counter=31.0, past=[*stage1, dm_(True)])["rules"]["kept"])
        with mock.patch.object(dm.history, "load", return_value=[]) as load:  # his history by default
            self.assertTrue(self.judge(None, ss, [], moving=10.0)["rules"]["kept"])
        load.assert_called_once_with()

    def test_tap_keeps_the_last_first_shots_for_the_live_warning(self) -> None:
        shots = [(i, "still") for i in range(10)] + [(10 + i, "moving" if i < 6 else "counter" if i < 8 else "still") for i in range(20)]
        r = self.judge(None, [s(0, 0)], [], shots=shots)["rules"]
        self.assertEqual(r["recent"], {"n": 20, "moving_pct": 30.0, "counter_pct": 10.0})
        r = self.judge({"guns": ["weapon_ak47"], "rule": "hs"}, [s(0, 0)], [], shots=shots)["rules"]
        self.assertNotIn("recent", r)  # under "hs" no moving warning

    def test_hs_rule_counts_headshot_kills_and_nothing_measured_is_unjudged(self) -> None:
        setup = {"guns": ["weapon_m4a1_silencer"], "rule": "hs"}
        out = self.judge(setup, [s(0, 0, 0, "weapon_m4a1_silencer"), s(1, 4, 2, "weapon_m4a1_silencer")], [], on_map_s=300.0)
        r = out["rules"]
        self.assertEqual((out["score"], r["counted"]), (4.0, 2))
        self.assertEqual([(c["what"], c["value"], c["ok"]) for c in r["checks"]][:-1],
                         [("your guns (% of kills)", 100.0, True), ("bursts past 5 bullets (%)", None, None),
                          ("headshot kills (%)", 50.0, True)])
        self.assertTrue(r["kept"])
        self.assertEqual((r["raw_10min"], r["lost"]), (8.0, {"not headshots": 2}))
        self.assertIn("lost 2 to: not headshots 2", dm.report(r))
        out = self.judge(None, [], [], on_map_s=30.0, moving=None)
        self.assertEqual((out["score"], out["rules"]["kept"], out["rules"]["first_shots"]), (None, None, 0))
        self.assertEqual((out["rules"]["raw_10min"], out["rules"]["lost"]), (None, {}))
        self.assertEqual(dm.report(out["rules"]),
                         "rule tap, 0/0 kills counted: offline games (bots, not Valve's DM) 0 (kept, <= 0)")
        self.assertEqual(dm.report({}), "rule None, 0/0 kills counted: nothing measured")

    def test_judge_reads_a_real_input_log(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "in.csv.gz"
            with gzip.open(log, "wt") as f:  # one first shot with A held, one after a counter-strafe
                f.write("# anchor unix=100.000 xtime=0\n0,k+,a,,\n400,b+,1,,\n450,b-,1,,\n500,k-,a,,\n"
                        "3000,k+,a,,\n3300,k-,a,,\n3310,k+,d,,\n3380,k-,d,,\n3450,b+,1,,\n3500,b-,1,,\n")
            ss = [s(100.0, 0), s(100.6, 1), s(103.7, 2)]  # a kill after each
            out = dm.judge(A, ss, [log], [], [(100.0, 110.0)], 600.0, Path(tmp), Path(tmp))
        self.assertEqual((out["rules"]["first_shots"], out["rules"]["checks"][2]["value"]), (2, 50.0))
        self.assertEqual(out["rules"]["checks"][3]["value"], 50.0)  # 1 counter of 2 stops from movement
        self.assertEqual((out["rules"]["counted"], out["rules"]["lost"]), (1, {"moving first shot": 1}))



class LocalGamesTest(unittest.TestCase):
    def stamp(self, t: float) -> str:
        return time.strftime("%Y_%m_%d_%H%M%S", time.localtime(t))

    def test_a_local_server_log_in_the_session_is_an_offline_game(self) -> None:
        t0 = 1_800_000_000.0
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            self.assertEqual(dm.local_games([(t0, t0 + 600)], d / "none"), 0)  # no logs folder
            (d / f"{self.stamp(t0 - 3600)}.log").write_text("")      # an earlier drill
            (d / "notes.log").write_text("")                          # not CS2's name
            self.assertEqual(dm.local_games([(t0, t0 + 600)], d), 0)
            (d / f"{self.stamp(t0 - 30)}.log").write_text('L x: Started:  "de_dust2"\n')  # loaded just before GSI said DM
            (d / f"{self.stamp(t0 - 30)}_001.log").write_text("")    # the same game's next file
            (d / f"{self.stamp(t0 + 300)}_001.log").write_text('Started:  "de_inferno"')  # a second one mid-session
            (d / f"{self.stamp(t0 + 200)}.log").write_text('Started:  "<empty>"')  # CS2's own menu map at launch
            (d / f"{self.stamp(t0 + 250)}_002.log").mkdir()  # unreadable
            self.assertEqual(dm.local_games([(t0, t0 + 600)], d), 2)
            with mock.patch.object(dm, "analyze_log_window", return_value=None):
                out = dm.judge(A, [s(0, 0), s(1, 5)], [], [], [(t0, t0 + 600)], 600.0, d, d)
            self.assertIsNone(out["score"])  # bots: nothing to score
            self.assertEqual(out["rules"]["checks"][-1]["value"], 2)
            self.assertFalse(out["rules"]["kept"])


def test_logs_folder_from_the_steam_library(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.undo()  # conftest's fence on _logs_dir
    logs = tmp_path / "game" / "csgo" / "logs"
    logs.mkdir(parents=True)
    t = time.time()
    (logs / f"{time.strftime('%Y_%m_%d_%H%M%S', time.localtime(t))}.log").write_text('Started:  "de_dust2"')
    monkeypatch.setattr(dm.paths, "cs2_dir", lambda: tmp_path)
    assert dm.local_games([(t - 10, t + 10)]) == 1
    monkeypatch.setattr(dm.paths, "cs2_dir", lambda: None)
    assert dm.local_games([(t - 10, t + 10)]) == 0


if __name__ == "__main__":
    unittest.main()
