"""The xhair, strafe, spray, nades and timings server drills: registered, their key cfgs,
their self-tests, their drills.json entries, the server before the workshop, and the console
fallbacks scored their own way (strafe from the input log, timings typed). The dm drill is
official deathmatch, on no server of ours."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from coach import (gui_data, launch, nadedrill, peekserver, serverdrills, spraydrill, strafedrill, timingsdrill, utildrill,
                   xhairreplay)
from coach import drillplan, nadefresh, nadetest
from coach import practice as P
from tests.test_xhairreplay import duel

MODS = {"xhair": (xhairreplay, "XhairReplay", "xhair"), "strafe": (strafedrill, "StrafeDrill", "strafe"),
        "spray": (spraydrill, "SprayDrill", "spray")}
MATCHES = [{"map": "de_dust2", "lost_duels": [duel(), duel("Mid")]}]


class RegisteredTest(unittest.TestCase):
    def test_each_drill_is_a_server_drill_with_keys_and_a_selftest(self) -> None:
        for drill, (mod, plugin, prefix) in MODS.items():
            sd = serverdrills.get(drill)
            assert sd is not None and sd.selftest is not None
            self.assertEqual((sd.plugin, sd.client_cfg, sd.selftest.map), (plugin, mod.CLIENT_CFG, "de_dust2"))
            cfg = mod.client_cfg()
            self.assertIn(f'bind "F6" "css_{prefix}_again"', cfg)
            self.assertIn(f'bind "F7" "css_{prefix}_next"', cfg)

    def test_write_puts_the_key_cfg_next_to_the_spots(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            for mod, _, _ in MODS.values():
                mod.write(MATCHES, Path(tmp))
                self.assertEqual((Path(tmp) / f"{mod.CLIENT_CFG}.cfg").read_text(), mod.client_cfg())

    def test_xhair_session_has_laps(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            xhairreplay.write(MATCHES, Path(tmp))
            self.assertEqual(xhairreplay.session("de_dust2", Path(tmp), laps=1)["laps"], 1)
            self.assertEqual(xhairreplay.session("de_dust2", Path(tmp))["laps"], 0)


NEW = {"nades": (nadedrill, "NadeDrill", "nade"), "timings": (timingsdrill, "TimingsDrill", "timing"),
       "util": (utildrill, "UtilityDrill", "util")}


class NewDrillsTest(unittest.TestCase):
    def test_registered_with_keys_and_the_modules_selftest(self) -> None:
        for drill, (mod, plugin, prefix) in NEW.items():
            sd = serverdrills.get(drill)
            assert sd is not None and sd.selftest is not None
            self.assertEqual((sd.plugin, sd.client_cfg, sd.selftest.map), (plugin, mod.CLIENT_CFG, "de_dust2"))
            tm = nadetest if drill == "nades" else mod  # the nades self-test lives in coach/nadetest.py
            session = nadefresh.session if drill == "nades" else mod.session   # its spot file rebuilt when stale
            score = nadefresh.score if drill == "nades" else mod.score   # a resumed session over the crashed one
            self.assertEqual((sd.maps, sd.session, sd.score), (mod.maps, session, score))
            self.assertEqual((sd.selftest.stage, sd.selftest.checks), (tm.test_stage, tm.test_checks))
            cfg = mod.client_cfg()
            self.assertIn(f'bind "F6" "css_{prefix}_again"', cfg)
            self.assertIn(f'bind "F7" "css_{prefix}_next"', cfg)
        self.assertIn('bind "F8" "css_nade_show"', nadedrill.client_cfg())

    def test_every_server_drill_in_drills_json_scores_from_its_plugin(self) -> None:
        plan = {d["id"]: d for d in drillplan.read(gui_data.DRILLS)["drills"]}
        # spray: Recoil Master, a workshop map in his own CS2, until he masters it (kuhy, 2026-12-20);
        # its SprayDrill server drill stays registered, off the plan (its maps kept in "plugin_maps")
        self.assertEqual(plan["spray"]["launch"]["workshop"], [{"id": 3100869952, "map": "recoil_master"}])
        self.assertEqual((plan["spray"]["score"], plan["spray"]["launch"].get("server")), ("self", None))
        for drill, sd in serverdrills.DRILLS.items():
            if drill == "spray":
                continue
            d = plan[drill]
            self.assertTrue(d["launch"]["server"], drill)
            self.assertEqual(d["score"], "log", drill)
            self.assertIn(d["metric"], sd.score([]), drill)
            self.assertIn("de_dust2", d["launch"]["maps"], drill)
        # dm: official deathmatch he queues (kuhy), judged by the coach; the other console fallbacks stay
        self.assertIsNone(serverdrills.get("dm"))
        self.assertEqual((plan["dm"]["launch"], plan["dm"]["score"]), ({"mode": "deathmatch"}, "dm"))
        self.assertEqual((plan["timings"]["launch"]["exec"], plan["timings"]["console_score"]), ("prac", "self"))
        self.assertEqual((plan["nades"]["launch"]["exec"], plan["nades"].get("console_score")), ("prac", None))


class StageTest(unittest.TestCase):
    def stage(self, mod, data: bool) -> tuple[dict, list[dict]]:
        with tempfile.TemporaryDirectory() as src, tempfile.TemporaryDirectory() as tmp:
            if data:
                mod.write(MATCHES, Path(src))
            real = mod.spot_file
            with mock.patch.object(mod, "spot_file", lambda mp, folder=Path(src): real(mp, folder)), \
                    mock.patch.object(xhairreplay.setups, "load_matches", return_value=MATCHES):
                opts = mod.test_stage(Path(tmp), 1)
                staged = json.loads(real("de_dust2", opts["folder"]).read_text())
                body = mod.session("de_dust2", **opts)
            return opts | {"body": body}, staged

    def test_stage_from_the_data_file_or_the_matches(self) -> None:
        for mod, _, _ in MODS.values():
            for data in (True, False):
                opts, staged = self.stage(mod, data)
                self.assertEqual(len(staged), 4 if mod is xhairreplay else 1)  # xhair: the turned flick spot and 2 angle spots too
                self.assertEqual(opts["body"]["laps"], 4 if mod is strafedrill else 1)
        self.assertEqual(self.stage(spraydrill, True)[0]["body"]["per_spot"], 2)


IDLE = {"idle": 0, "idle_fired": 0, "idle_armed": False}  # a held pause before the rep (coach.safety)
HUD = {"hud_lines": 1, "hud_said": "First 10: 7/10 on him"}  # one sentence on the HUD (coach.spraybig)


class ChecksTest(unittest.TestCase):
    def test_checks_pass_on_good_reps_only(self) -> None:
        good = {"xhair": [{"result": "timeout_missed", "spot": 1, "hint": True, "from": "killer", "seen_t": 0.5, "hidden_s": 1.0,
                          "shots": 1, "hits": 0, "first_head": None, "won": False, "draw_s": 0.7, "idle_armed": True, "idle": 0, "scoped": None},
                         {"result": "won", "hint": False, "off_deg": 4.2, "height_off": -3.0, "hits": 2, "grace": 0.5, "seen_t": 0.7, "sight": "trace", "on_deg": 0.62,
                          "kind": "height", "from": "decoy", "draw_s": 0.62, "won": True, "shots": 2, "first_head": True,
                          "spot": 1, "test": 1, "test_rep": 1, "test_len": 2, "hidden_s": 0.0, **IDLE, "idle": 1,
                          "trigger_s": 0.2, "speed_on": 10.0, "stopped_ms": 300.0, "still_limit": 81.6},
                         {"result": "won_spray", "hint": False, "kind": "flick", "seen_t": 0.0, "start_off": 60.4, "grace": 0.75, "draw_s": 0.9,
                          "start_visible": True, "fire_from": 0.95, "secs": 1.3, "engaged_s": 0.95, "engaged_by": "saw you",  # idea 1797771641-2
                          "won": False, "shots": 9, "hits": 3, "first_head": True, "spot": 2, "test": 1, "test_rep": 2, "test_len": 2, "hidden_s": 0.4, **IDLE}],
                "strafe": [{"result": "lost", "speed": 12.0, "moving": False, "stop": "counter", "taps": 1, "dmg_dealt": 0, "bot_hp_end": 100,
                            "clean": False, "shown_fast_ms": 16, "long": True, "first_hit": "chest",
                            "over": None, "up_ms": None, "away": ["idle", "scoreboard"], "away_s": 4.6,
                            "streak": 2, "held_s": 1.0, "shot_speeds": [12.0], "burst_moving": 0, "moving_shot_n": None},
                           {"result": "moving", "stop": "counter", "moving": True, "speed": 90.0, "limit": 73.1, "over": 16.9,
                            "shot_speeds": [12.0, 90.0], "burst_moving": 1, "moving_shot_n": 2},
                           {"result": "parked", "shown_fast_ms": None},
                           {"result": "won", "kind": "w", "taps": 1, "stop": "counter", "moving": False, "dist": 871}],
                "spray": [{"result": "spray", "bullets": 10, "hits": 7, "hits_first10": 7, "hits_of_10": 3, "sight": "nudged", "held_off": 1,
                           "within": 6, "perfect": False, "cone": 1.36, "tally": 2, **HUD}, {"result": "released", "bullets": 4, **HUD}]}
        good["xhair"] = [HUD | {"burst_max": 1, "burst_u": 800, "weapon": "weapon_ak47"} | r for r in good["xhair"]]  # idea 1797606364-4
        good["xhair"] = [r | {"place": i == 0, "place_s": 0.5 if i == 0 else None} for i, r in enumerate(good["xhair"])]  # idea 1797606364-2
        good["xhair"].insert(1, {"event": "away", "why": "idle", "spot": 1, "idle_s": 0.05})  # idea 1797606364-0: the staged pause,
        good["xhair"][2]["afk_s"] = 1.1  # then its spot again
        good["xhair"][3:3] = [good["xhair"][3] | {"result": "void", "secs": 0.3, "engaged_s": None}]  # idea 1797771641-2
        good["xhair"] += [{"event": "complete", "reps": 3}]
        bad = {"xhair": [{"result": "timeout", "off_deg": None, "hits": 0}],
               "strafe": [{"result": "timeout", "speed": None, "moving": None}],
               "spray": [{"result": "burst", "bullets": 3, "hits": 3}]}
        for drill, (mod, _, _) in MODS.items():
            self.assertTrue(all(ok for _, ok in mod.test_checks(good[drill])), drill)
            self.assertFalse(any(ok for _, ok in mod.test_checks(bad[drill])), drill)

    def test_xhair_on_deg_out_of_range_fails(self) -> None:
        on = dict(xhairreplay.test_checks([{"on_deg": 2.5}]))["on his head scaled with his distance (0.4 to 2.5 degrees)"]
        self.assertTrue(on)
        self.assertFalse(dict(xhairreplay.test_checks([{"on_deg": 3.0}, {"on_deg": 0.2}]))[
            "on his head scaled with his distance (0.4 to 2.5 degrees)"])

    def test_xhair_draw_check(self) -> None:
        name = "the clock started with his gun out (draw_s logged, under the 4 s cap)"
        self.assertTrue(dict(xhairreplay.test_checks([{"result": "won", "draw_s": 1.2}, {"event": "complete"}]))[name])
        for bad in ([], [{"result": "won", "draw_s": 4.0}], [{"result": "won", "draw_s": 0.5}, {"result": "lost"}]):
            self.assertFalse(dict(xhairreplay.test_checks(bad))[name], bad)

    def test_xhair_flick_check(self) -> None:
        name = "a rep seen in its first 0.1 s is a flick, with its own grace"
        flick = {"kind": "flick", "seen_t": 0.0, "start_off": 47.3, "grace": 0.64}
        self.assertTrue(dict(xhairreplay.test_checks([flick, {"kind": "height", "seen_t": 0.3}, {"kind": "angle"}]))[name])
        for bad in ({**flick, "grace": 0.5}, {**flick, "kind": "height"}, {**flick, "start_off": None},
                    {"kind": "flick", "seen_t": 0.2}):
            self.assertFalse(dict(xhairreplay.test_checks([bad]))[name], bad)


class LaunchTest(unittest.TestCase):
    DRILL = {"id": "xhair", "launch": {"workshop": [{"id": 1, "map": "aim_botz"}], "exec": "coachlog",
                                       "maps": ["de_dust2"], "server": True}}

    def target(self, usable: bool) -> dict:
        with mock.patch.object(launch, "_sessions_of", return_value=[]), \
                mock.patch.dict(serverdrills.DRILLS, {"xhair": serverdrills.DRILLS["xhair"].__class__(
                    **{**serverdrills.DRILLS["xhair"].__dict__, "maps": lambda ms: ms})}), \
                mock.patch.object(peekserver, "usable", return_value=usable), \
                mock.patch.object(peekserver, "connect_cmd", return_value="connect x"), \
                mock.patch.object(launch, "cfg_ready", return_value=True), \
                mock.patch.object(launch.cs2ctl, "workshop_state", return_value={"subscribed": True, "map": "aim_botz"}):
            return launch.target(self.DRILL)

    def test_server_first_then_the_workshop(self) -> None:
        t = self.target(True)
        self.assertEqual((t["server"], t["map"], t["cmd"]), ("xhair", "de_dust2", "exec cs2coach_xhair; connect x"))
        t = self.target(False)
        self.assertEqual((t.get("server"), t["map"], t["cmd"], t["exec"]),
                         (None, "aim_botz", "map_workshop 1 aim_botz", "coachlog"))


class StrafeFallbackTest(unittest.TestCase):
    def test_console_strafe_scores_from_the_input_log(self) -> None:
        d = {"id": "strafe", "score": "log", "console_score": "input", "metric": "moving_pct", "minutes": 10}
        a = {"drill": "strafe", "started": 1000.0, "server": None}
        seen: list[str] = []
        with mock.patch.object(P, "_drill", return_value=d), mock.patch.object(P, "_samples", return_value=[]), \
                mock.patch.object(P, "_input_logs", return_value=[]), \
                mock.patch.object(P, "_score", lambda dd, *a: seen.append(dd["score"]) or 12.0), \
                mock.patch.object(P.gamelog, "score") as g, mock.patch.object(P.cs2ctl, "cs2_running", return_value=False):
            ev = P.evidence(a, now=2000.0)
        self.assertEqual((ev["score"], seen, ev["ask_score"]), (12.0, ["input"], False))
        g.assert_not_called()


class NewFallbackTest(unittest.TestCase):
    def evidence(self, d: dict, server: str | None) -> tuple[dict, list[str]]:
        a = {"drill": d["id"], "started": 1000.0, "server": server}
        seen: list[str] = []
        with mock.patch.object(P, "_drill", return_value=d), mock.patch.object(P, "_samples", return_value=[]), \
                mock.patch.object(P, "_input_logs", return_value=[]), \
                mock.patch.object(P, "_score", lambda dd, *a: seen.append(dd["score"]) or 21.0), \
                mock.patch.object(serverdrills, "rows", return_value=[]), \
                mock.patch.object(P.cs2ctl, "cs2_running", return_value=False):
            return P.evidence(a, now=2000.0), seen

    def test_console_timings_is_typed(self) -> None:
        tm = {"id": "timings", "score": "log", "console_score": "self", "metric": "timings_recalled", "minutes": 15}
        ev, seen = self.evidence(tm, None)
        self.assertEqual((seen, ev["ask_score"]), (["self"], True))

    def test_on_the_server_both_score_from_the_plugin(self) -> None:
        for d in ({"id": "timings", "score": "log", "console_score": "self", "metric": "timings_recalled", "minutes": 15},):
            ev, seen = self.evidence(d, "s1")
            self.assertEqual((seen, ev["score"], ev["log_lines"], ev["ask_score"]), ([], None, 0, True))


if __name__ == "__main__":
    unittest.main()
