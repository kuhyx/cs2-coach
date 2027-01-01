"""coach.tradedrill: trade spots from his matches, the session, score, self-test and registration."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from coach import drillplan, gui_data, pluginbuild, serverdrills, trademaster, tradevoid
from coach import tradedrill as T
from coach import tradefast


def chance(outcome: str, place: str = "LongDoors", killer_dist: int = 500, gun: str = "AK-47") -> dict:
    return {"round": 3, "tick": 100, "place": place, "outcome": outcome,
            "me": {"weapon": gun, "pos": [1.0, 2.0, 3.0], "ang": [0.0, 90.0]},
            "mate": {"pos": [4.0, 5.0, 6.0], "ang": [1.0, 45.0]},
            "killer": {"weapon": "tec9", "pos": [7.0, 8.0, 9.0], "ang": [2.0, -135.0]},
            "dist": 300, "killer_dist": killer_dist, "seen_s": 0.5}


def rep(result: str, secs: float | None = 1.2, t: float = 100.0) -> dict:
    return {"t": t, "result": result, "traded": result == "traded", "secs": secs, "cue_s": 1.5, "killer_placed": True,
            "mate_feed": "tec9", "killer_weapon": "weapon_tec9", "saw_s": 0.5, "saw_by": "trace", "first_shot_s": 0.7, "dmg_dealt": 1,
            "killer_hp_end": None if result == "traded" else 1, "speed": 3.0, "limit": 73.1, "moving": False, "stop": "still",
            "killer_armor": 0, "killer_helmet": False, "killer_hp_after": None, "followup_s": None,
            "cue_speed": 2.0, "cue_off_deg": 8.5, "shot_off_deg": 1.2,
            "flinch": False, "flinch_shot_s": None}


class SpotsTest(unittest.TestCase):
    def test_a_chance_as_the_plugins_spot(self) -> None:
        s = T.spot(chance("missed"))
        self.assertEqual(s["label"], "Mate down at Long Doors")
        self.assertEqual((s["me"]["weapon"], s["me"]["pos"], s["me"]["ang"]), ("weapon_ak47", [1.0, 2.0, 3.0], [0.0, 90.0]))
        self.assertEqual((s["mate"]["weapon"], s["mate"]["pos"]), ("weapon_ak47", [4.0, 5.0, 6.0]))
        self.assertEqual((s["killer"]["weapon"], s["killer"]["armor"], s["killer"]["helmet"]), ("weapon_tec9", 100, True))
        self.assertEqual(T.spot(chance("missed", gun="Knife"))["me"]["weapon"], T.FALLBACK_GUN)
        self.assertFalse(s["headshot"])
        self.assertTrue(T.spot(chance("missed") | {"headshot": True})["headshot"])

    def test_per_map_let_go_first_then_newest(self) -> None:
        old = {"map": "de_dust2", "trade_chances": [chance("traded", "Old"), chance("missed", "OldMiss")]}
        new = {"map": "de_dust2", "trade_chances": [chance("mate_traded", "New"), chance("died", "NewDied"),
                                                    chance("missed", "NewMiss")]}
        other = {"map": "de_mirage", "trade_chances": [chance("missed") | {"seen_s": None},
                                                       {k: v for k, v in chance("missed").items() if k != "seen_s"}]}
        got = T.spots([old, new, other])
        self.assertEqual(list(got), ["de_dust2"])
        self.assertEqual([s["label"].removeprefix("Mate down at ") for s in got["de_dust2"]],
                         ["New Miss", "Old Miss", "New Died", "New", "Old"])

    def test_write_maps_session_and_cfg(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            files = T.write([{"map": "de_dust2", "trade_chances": [chance("missed")]}], out)
            self.assertEqual([f.name for f in files], ["trades_de_dust2.json"])
            self.assertIn("css_trade_again", (out / f"{T.CLIENT_CFG}.cfg").read_text())
            self.assertEqual(T.maps(["de_mirage", "de_dust2"], out), ["de_dust2"])
            s = T.session("de_dust2", folder=out)
            self.assertEqual((s["wins_needed"], s["trade_s"], len(s["spots"])), (2, 5.0, 1))
            self.assertEqual(s["spots"][0]["limit"], T.limit("weapon_ak47"))
            self.assertEqual((s["park_reps"], T.session("de_dust2", folder=out, park_reps=3)["park_reps"]), (8, 3))

    def test_write_reads_his_matches(self) -> None:
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(T.setups, "load_matches", return_value=[{"map": "de_nuke", "trade_chances": [chance("died")]}]):
            self.assertEqual([f.name for f in T.write(out=Path(d))], ["trades_de_nuke.json"])


class ScoreTest(unittest.TestCase):
    def test_traded_pct_and_median_secs_once_ended(self) -> None:
        rs = [rep("traded", 1.0), rep("lost", 0.8) | {"saw_s": 0.3}, rep("traded", 2.0) | {"saw_s": 1.1},
              rep("missed_unseen", 5.1) | {"saw_s": None}, {"t": 101.0, "event": "late_kill", "spot": 1, "late_s": 0.45},
              {"t": 200.0, "event": "complete", "cleared": 2, "spots": 2}]
        g = T.score(rs)
        self.assertEqual((g["reps"], g["traded"], g["traded_pct"], g["secs"]), (4, 2, 50.0, 1.5))
        self.assertEqual(g["results"], {"traded": 2, "lost": 1, "missed_unseen": 1})
        self.assertEqual((g["saw_s"], g["late_kills"], g["knifed"]), (0.5, 1, 0))
        self.assertEqual(T.score(rs, wins=[(300.0, 400.0)])["late_kills"], 0)
        self.assertEqual((g["complete"], g["ended"], g["cleared"]), (True, "complete", 2))

    def test_too_few_reps_no_score_yet_and_windows(self) -> None:
        self.assertIsNone(T.score([rep("traded")] * 3)["traded_pct"])
        self.assertEqual(T.score([rep("traded")] * 10)["traded_pct"], 100.0)
        g = T.score([rep("traded", t=100.0), rep("lost", t=900.0)], wins=[(90.0, 110.0)])
        self.assertEqual(g["reps"], 1)
        self.assertIsNone(T.score([])["traded_pct"])


class SelfTestTest(unittest.TestCase):
    def test_stage_nearest_killers_at_1_hp(self) -> None:
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as src:
            T.write([{"map": T.TEST_MAP, "trade_chances": [chance("missed", killer_dist=900), chance("died", killer_dist=200),
                                                           chance("traded", killer_dist=None)]}], Path(src))
            with mock.patch.object(T, "OUT", Path(src)), \
                    mock.patch.object(T, "spot_file", side_effect=lambda mp, folder=Path(src): folder / f"trades_{mp}.json"):
                opts = T.test_stage(Path(d), 2)
            ss = json.loads((Path(d) / "trades" / f"trades_{T.TEST_MAP}.json").read_text())
        self.assertEqual((opts["wins_needed"], opts["park_reps"], opts["past"]), (1, 3, []))  # no spot left out
        self.assertEqual([s["killer_dist"] for s in ss], [150.0, 1000.0])  # nearest first, one band each
        self.assertEqual({s["killer"]["health"] for s in ss}, {1})
        self.assertEqual((ss[0]["killer"]["pos"], ss[0]["killer"]["ang"]), ([1.0, 152.0, 3.0], [0.0, 90.0]))
        self.assertEqual(len(ss[0]["probes"]), 3)  # the map's real spots, coach.tradeswing
        self.assertNotIn("probes", ss[1])

    def test_checks(self) -> None:
        late = {"event": "late_kill", "spot": 2, "late_s": 0.5}
        reps = [rep("traded") | {"spot": 1, "run": 1, "hint": False}, rep("traded_moving") | {"spot": 2, "run": 1, "hint": False, "speed": 150.0, "moving": True, "stop": "moving"},
                rep("missed_unseen") | {"spot": 2, "run": 2, "hint": False, "saw_s": None, "saw_by": None,  # looked away (tradeseen)
                                       "los_s": 0.02, "los_turn": "RIGHT 90"},
                rep("void") | {"spot": 2, "run": 3, "hint": True, "killer_hp_end": None, "killer_died_by": {"by": "self"}},
                rep("traded") | {"spot": 2, "run": 3, "hint": True}, late,
                {"result": "afk", "spot": 1, "run": 1, "traded": False, "why": "idle", "phase": "wait", "idle_s": 8.0},  # tradeafk
                rep("lost_hit") | {"spot": 1, "run": 1, "hint": False, "stage": 1, "killer_hp_after": 6, "my_hits": 1,
                                     "test_follow": True, "afk_s": 9.0, "flinch": True, "flinch_shot_s": 0.25},
                rep("traded") | {"spot": 1, "run": 2, "hint": False, "stage": 1, "test_still": True, "cue_s": 2.55}]
        for r in reps[:5]:
            r["stage"] = 0
        for r in reps:
            r |= {"band": r["spot"] - 1, "open": 0 if r is reps[0] else 1}
        for i, r in enumerate(x for x in reps if "result" in x):
            r |= {"knifed": i == 2, "los_from_start": True, "swing_u": 0}
        reps[0]["ready_s"] = 2.0  # the first rep waited for the bot's input (coach.tradeready)
        for r in reps:
            r["lap"] = 1
        reps.append({"event": "swing_probe", "label": "x", "los_from_start": False, "swing_u": 120})
        reps += [{"event": "swing_probe", "label": "y", "los_from_start": False, "swing_u": None},  # coach.tradereach
                 {"event": "no_trade_spot", "spot": None, "label": "y", "me": [1, 2, 3], "killer": [4, 5, 6], "probe": True}]
        # spot 2 parked after its 3 reps (coach.tradepark.TEST_PARK); lap 2 opens with it (1 of 3 traded), filled with spot 1
        # between its reps, a miss after a trade, parked again at its 3rd rep; lap 3: it first (3 of 6), parked;
        reps += [rep(res) | {"spot": spot, "lap": 2, "run": run, "hint": False, "stage": 1, "band": spot - 1, "open": 1, "knifed": False,
                             "los_from_start": True, "swing_u": 0, "parked": back} for res, spot, run, back in
                 (("traded", 2, 1, True), ("traded", 1, 1, False), ("lost", 2, 1, False), ("traded", 2, 2, False), ("traded", 1, 1, False))]
        # its first kill is slow (coach.trademaster), so the spot comes again
        reps += [rep("traded", secs) | {"spot": 2, "lap": 3, "run": run, "hint": False, "stage": 1, "band": 1, "open": 1, "window_s": 1.8,
                                        "slow": run == 1, "knifed": False, "parked": run == 1, "los_from_start": True, "swing_u": 0} for secs, run in ((1.9, 1), (1.2, 2))]
        reps += [{"event": "won", "lap": 2, "pct": 80, "active_min": 1.0}, {"event": "timeup", "lap": 3}]
        for r in reps:
            r |= {"window_s": r.get("window_s"), "slow": r.get("slow", False), "lap_spots": [1, 2]}
        for r in reps:  # held on the spot; the first rep's staged drift put back once (coach.tradeleash)
            r |= {"drift_u": 100.0, "leash_resets": 1, "cue_s": 2.0} if r is reps[0] else {"drift_u": 2.5, "leash_resets": 0}
        for r in (x for x in reps if "result" in x):  # coach.tradesight
            r |= {"moved_u": 0.0, "fight_s": 1.6 if r is reps[0] else 2.04 if r.get("los_turn") else None, "from_sight": False, "trade_s": T.TRADE_S,
                  "killer_first_shot_s": 1.7 if r is reps[0] else None}  # the killer waited after saw_s (coach.tradekiller)
            r |= {"saw_pos": [1.0, 2.0, 3.0], "saw_view_off_deg": 9.5, "saw_traces_of_3": 3} if r.get("saw_s") is not None else {}
            r |= {"shot_pos": [1.0, 2.0, 3.0]} if r.get("first_shot_s") is not None else {}  # coach.tradeseen
            r |= {"saw_pos": [1.0, 2.0, 3.0], "saw_view_off_deg": 90.0, "saw_traces_of_3": 3} if r.get("los_turn") else {}
            r |= {"hold_u": 24.0, "killer_drift_u": 27.0, "killer_pulls": 2, "pull_u": 3.0} if "secs" in r else {}  # coach.tradehold
            r |= {"tap_far": False, "held": False, "tap_gap_ms": None, "scaffold": False}  # coach.tradetap, tradescaffold
            r |= {"hud_lines": 1, "hud_cue": "TRADE!", "hud_cue_ms": 0, "stop_rule_ok": True, "aim": None}  # tradebig, firststop, tradeaim
        for i, r in enumerate(x for x in reps if "result" in x):  # the knife rep's cue waited for its gun (coach.tradegun)
            r |= {"gun_ready_s": 0.8, "gun_held_s": 1.4 if i == 2 else 0.0, "gun_out": i == 2}
            r |= {"cue_s": r["cue_s"] + 1.4} if i == 2 else {}
        lost2 = next(r for r in reps if r.get("lap") == 2 and r["result"] == "lost")  # a non-trade too
        lost2 |= {"result": "traded_held", "tap_far": True, "held": True, "tap_gap_ms": 110}
        at = reps.index(lost2) + 1  # 2 uncounted P250 reps (coach.tradescaffold)
        reps[at:at] = [lost2 | {"result": "traded", "traded": True, "held": False, "scaffold": True, "weapon": "weapon_p250"}] * 2
        walk = [r for r in reps if r.get("spot") == 2 and r.get("lap", 1) >= 2 and not r.get("scaffold")]  # coach.tradeaim
        for i, r in enumerate(walk):  # 40° left twice, then told
            r |= {"saw_yaw_deg": 40.0, "look": None} if i < 2 else {"look": "left"}
        for r in reps:
            r.setdefault("look", None)
        counted = tradevoid.counted([r for r in reps if "result" in r])
        for r, n in zip(counted, trademaster.streaks(counted)):  # coach.trademaster
            r["streak"] = n
        for r in (x for x in reps if "result" in x):  # coach.tradeshots
            shot = [r["first_shot_s"]] if r.get("first_shot_s") is not None else []
            r |= {"shots": shot, "hits": [[0.8, 6, 1]] * r.get("my_hits", 0), "kill_after_hit_s": None,
                  "bullets_left": 11, "again_s": None}
        slow = next(r for r in reps if r.get("lap") == 3)
        slow |= {  # the staged slow follow-up
            "test_again": True, "killer_hp_after": 400, "followup_s": 0.4, "again_s": 0.4, "my_hits": 2,
            "shots": [0.7, 1.1], "hits": [[0.7, 400, 1], [1.1, 0, 1]], "kill_after_hit_s": 0.4}
        ok = dict(T.test_checks(reps + [{"event": "ready", "build": pluginbuild.source_id("TradeDrill")}]))  # coach.pluginbuild
        self.assertEqual([k for k, v in ok.items() if not v], [tradefast.CHECK])  # no seeded spot: test_tradefast
        self.assertFalse(dict(T.test_checks([rep("traded") | {"saw_s": None}]))[
            "a trade logged when I first saw and shot the killer, and my damage"])
        bad = dict(T.test_checks([rep("lost") | {"result": "?", "killer_placed": False, "cue_s": 4.0,
                                                    "mate_feed": "suicide", "stop": None, "killer_armor": 100,
                                                    "killer_hp_after": 0, "cue_off_deg": None, "saw_by": None,
                                                    "flinch": None}]))
        self.assertFalse(any(bad.values()))
        self.assertFalse(any(dict(T.test_checks([])).values()))
        self.assertFalse(dict(T.test_checks([rep("traded") | {"killer_helmet": None}]))[T.ARMOR])  # not logged


class RegisteredTest(unittest.TestCase):
    def test_a_server_drill_in_the_plan(self) -> None:
        sd = serverdrills.DRILLS["trade"]
        self.assertEqual((sd.plugin, sd.client_cfg), ("TradeDrill", T.CLIENT_CFG))
        self.assertTrue(sd.selftest.rows)  # type: ignore[union-attr]  # its checks see the late_kill rows
        d = next(x for x in drillplan.read(gui_data.DRILLS)["drills"] if x["id"] == "trade")
        self.assertEqual((d["metric"], d["score"], d["launch"]["server"], d["daily"]), ("traded_pct", "log", True, False))

    def test_main_prints_the_files(self) -> None:
        with mock.patch.object(T, "write", return_value=[Path("x.json")]), mock.patch("builtins.print") as p:
            T.main()
        p.assert_called_once_with(Path("x.json"))
