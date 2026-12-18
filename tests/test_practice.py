"""Drill sessions: start -> GSI posts + key log -> verified or refused.

CS2, Steam and netcon are faked; all files go to a temp dir.
"""
from __future__ import annotations

import gzip
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from coach import cs2ctl, peekserver
from coach import gui_data as G
from coach import ledger as L
from coach import practice as P

MAPS = {3070244462: "aim_botz", 3100869952: "recoil_master"}


class PracticeTest(unittest.TestCase):
    def setUp(self) -> None:
        self.video: list[str] = []
        self.tmp = Path(tempfile.mkdtemp())
        (self.tmp / "inputs").mkdir()
        (self.tmp / "cfg").mkdir()
        patches = [
            mock.patch.object(P, "DATA", self.tmp),
            mock.patch.object(P.recording.video, "_systemctl", lambda verb: self.video.append(verb)),
            mock.patch.object(cs2ctl, "DATA", self.tmp),
            mock.patch.object(P, "ACTIVE", self.tmp / "active.json"),
            mock.patch.object(P, "SAMPLES", self.tmp / "active_samples.jsonl"),
            mock.patch.object(cs2ctl, "GSI_TOKEN", self.tmp / "gsi_token"),
            mock.patch.object(P, "INPUTS", self.tmp / "inputs"),
            mock.patch.object(G, "DATA", self.tmp / "tracker.json"),
            mock.patch.object(L, "LEDGER", self.tmp / "cs2_ledger.json"),
            mock.patch.object(L, "KEY_FILE", self.tmp / "hmac.key"),
            mock.patch.object(cs2ctl, "cfg_dir", lambda: self.tmp / "cfg"),
            mock.patch.object(cs2ctl, "cs2_running", lambda: True),
            mock.patch.object(cs2ctl, "demo_open", lambda: False),
            mock.patch.object(peekserver, "running", lambda: False),
            mock.patch.object(cs2ctl, "netcon", lambda cmds: True),
            mock.patch.object(P, "_launch", lambda t: "netcon"),
            mock.patch.object(cs2ctl, "workshop_state",
                              lambda wid: {"id": wid, "subscribed": True, "map": MAPS.get(wid, "map")}),
            # no local server here (its drills: test_practice_peeks), whatever data/ holds
            mock.patch.object(peekserver, "usable", return_value=False),
            mock.patch.object(P.today, "minutes_for", return_value=None),  # any day: own minutes
            mock.patch.object(P.leadin, "_played", return_value=True),  # strafe itself, not its flow (test_leadin)
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        (self.tmp / "hmac.key").write_bytes(b"test-key")
        # On a minute boundary: active minutes are wall-clock buckets (else top-ups flake)
        self.t0 = time.time() // 60 * 60 - 1200

    def session(self, drill: str, mapname: str, mode: str, minutes: float,
                moving_every: int, kills_per_min: int = 0) -> None:
        """Start `drill`, then fake `minutes` of play: one first shot per 2 s, GSI every 10 s."""
        a = P.start(drill)
        a["started"] = self.t0
        P._save_active(a)
        with gzip.open(P.INPUTS / f"{drill}.csv.gz", "wt") as f:
            f.write(f"# anchor unix={self.t0:.3f} xtime=0\n")
            for i in range(int(minutes * 30)):
                t = 1000 + i * 2000
                f.write(f"{t},k+,a,,\n")
                if i % moving_every == 0:  # shoots while still holding A
                    f.write(f"{t + 400},b+,1,,\n{t + 450},b-,1,,\n{t + 500},k-,a,,\n")
                else:  # counter-strafes with D, then shoots
                    f.write(f"{t + 300},k-,a,,\n{t + 310},k+,d,,\n{t + 380},k-,d,,\n"
                            f"{t + 450},b+,1,,\n{t + 500},b-,1,,\n")
        for i in range(int(minutes * 6) + 1):
            P.on_gsi({"provider": {"steamid": "1"},
                      "map": {"name": mapname, "mode": mode, "phase": "live"},
                      "player": {"steamid": "1", "activity": "playing",
                                 "match_stats": {"kills": int(i / 6 * kills_per_min)},
                                 "weapons": {"weapon_0": {"name": "weapon_knife", "state": "holstered"},
                                             "weapon_1": {"name": "weapon_ak47", "state": "active"}},
                                 "state": {"round_killhs": 0}}})
        rows = [json.loads(x) for x in P.SAMPLES.read_text().splitlines()]
        for i, s in enumerate(rows):  # spread the posts over the simulated time
            s["t"] = self.t0 + 3.9 + i * 10  # 0.5 s after a first shot (dmopen.OPENING_S)
        P.SAMPLES.write_text("".join(json.dumps(s) + "\n" for s in rows))

    def refused(self, value: object = None) -> P.PracticeError:
        with self.assertRaises(P.PracticeError) as cm:
            P.finish(value)
        return cm.exception

    def test_strafe_verified_and_scored_from_inputs(self) -> None:
        self.session("strafe", "workshop/3070244462/aim_botz", "casual", 10.5, 5)
        ev = P.evidence(P._load_active(), now=self.t0 + 700)
        self.assertTrue(ev["verified"])
        self.assertGreaterEqual(ev["shots"], 30)
        self.assertEqual(ev["score"], 59.0)  # 4 in 5 counter-strafed, but 1 in 5 moving: held under the gate
        logged = P.finish()["logged"]
        self.assertEqual(L.done(time.strftime("%Y-%m-%d")), {"strafe"})
        s = G.load_tracker()["sessions"][-1]
        self.assertEqual((s["drill"], s["value"], s["verified"]), ("strafe", logged, True))
        self.assertIsNone(P.live())

    def test_wrong_map_is_refused(self) -> None:
        self.session("strafe", "de_mirage", "casual", 10.5, 5)
        e = self.refused()
        self.assertEqual(e.code, "unverified")
        self.assertFalse(e.detail["seen_map"])

    def test_afk_is_refused(self) -> None:
        self.session("strafe", "workshop/3070244462/aim_botz", "casual", 10.5, 5)
        for p in P.INPUTS.glob("*.csv.gz"):
            p.unlink()  # on the map, but no keyboard/mouse input
        self.assertEqual(self.refused().code, "unverified")

    def test_official_deathmatch_kills_with_his_guns_per_10_min_and_his_rules(self) -> None:
        with mock.patch.object(P.dmdrill, "OUT", self.tmp / "dm"), mock.patch.object(P.history, "HISTORY", self.tmp / "h.jsonl"):
            self.assertEqual(P.start("dm")["mode"], "deathmatch")  # no map: he queues it himself
            P.abort()
            self.session("dm", "de_dust2", "deathmatch", 10.5, 3, kills_per_min=3)
            out = P.finish()
            hist = P.history.load(self.tmp / "h.jsonl")
        rules = out["evidence"]["rules"]
        self.assertAlmostEqual(out["logged"], 20, delta=3)  # 30: a third moving
        self.assertEqual(rules["kills"] - rules["counted"], rules["lost"]["moving first shot"])
        self.assertEqual((rules["rule"], rules["guns"], rules["kept"]), ("tap", ["weapon_ak47"], False))
        self.assertEqual([c["ok"] for c in rules["checks"]], [True, True, False, True, None, True])  # Valve's DM; HS info
        self.assertEqual(G.load_tracker()["sessions"][-1]["evidence"]["rules"], rules)
        self.assertEqual(hist[-1]["evidence"]["rules"]["kept"], False)

    def test_self_scored_asks_for_value(self) -> None:
        self.session("timings", "de_mirage", "casual", 16.5, 3)  # a 15-min drill
        self.assertEqual(self.refused().code, "score")
        self.assertEqual(L.done(time.strftime("%Y-%m-%d")), {"timings"})  # credited before the typed score
        self.assertEqual(P.live()["stage"], "score")
        self.assertEqual(P.finish(8)["logged"], 8)

    def test_log_scored_without_a_log_falls_back_to_typed(self) -> None:
        self.session("spray", "workshop/3070244462/aim_botz", "casual", 10.5, 3)
        with mock.patch.object(P.gamelog, "log_files", lambda since: []):
            self.assertEqual(self.refused().code, "score")  # logging never came on
            self.assertEqual(P.finish(7)["logged"], 7)
        self.assertTrue(G.load_tracker()["sessions"][-1]["typed"])

    def test_log_scored_from_the_server_log(self) -> None:
        self.session("xhair", "workshop/3267302800/prefire_mirage", "casual", 16.5, 3)
        start = P._load_active()["started"]
        log = self.tmp / "L1.log"
        stamp = lambda t: time.strftime("L %m/%d/%Y - %H:%M:%S: ", time.localtime(t))  # noqa: E731
        log.write_text("".join(
            stamp(start + 60 + i) + f'"me<2><[U:1:1]><CT>" [0 0 0] attacked "B<{i + 9}><BOT><T>" [0 0 0] with "ak47" '
            f'(damage "99") (damage_armor "0") (health "1") (armor "0") (hitgroup "head")\n'
            + stamp(start + 60 + i) + f'"me<2><[U:1:1]><CT>" [0 0 0] killed "B<{i + 9}><BOT><T>" [0 0 0] with "ak47" (headshot)\n'
            for i in range(6)))
        with mock.patch.object(P.gamelog, "log_files", lambda since: [log]):
            self.assertEqual(P.finish()["logged"], 1)
        self.assertNotIn("typed", G.load_tracker()["sessions"][-1])

    def test_start_arms_the_drill_cfg_for_the_map_load(self) -> None:
        cfg = self.tmp / "cfg"
        P.start("strafe")
        self.assertEqual((cfg / cs2ctl.HOOK_CFG).read_text(), cs2ctl.HOOK_TEXT)
        self.assertIn("exec warmup\n", (cfg / cs2ctl.SESSION_CFG).read_text())
        P.abort()
        self.assertNotIn("exec", (cfg / cs2ctl.SESSION_CFG).read_text().replace("cs2-coach", ""))

    def test_refused_launch_disarms_the_drill_cfg(self) -> None:
        def refuse(t: dict) -> str:
            raise P.PracticeError("restart")
        with mock.patch.object(P, "_launch", refuse), self.assertRaises(P.PracticeError):
            P.start("strafe")
        self.assertNotIn("exec warmup", (self.tmp / "cfg" / cs2ctl.SESSION_CFG).read_text())

    def longer(self, minutes: int = 12) -> None:
        a = P._load_active()
        a["minutes"] = minutes
        P._save_active(a)

    def test_full_minutes_log_the_drill_and_start_the_next(self) -> None:
        self.session("strafe", "workshop/3070244462/aim_botz", "casual", 10.5, 5)
        with mock.patch.object(P, "next_drill", return_value="spray"):
            P.tick()
        self.assertEqual(G.load_tracker()["sessions"][-1]["drill"], "strafe")
        self.assertEqual(P._load_active()["drill"], "spray")
        self.assertIn("exec spray", (self.tmp / "cfg" / cs2ctl.SESSION_CFG).read_text())

    def test_last_drill_of_the_day_just_ends(self) -> None:
        self.session("strafe", "workshop/3070244462/aim_botz", "casual", 10.5, 5)
        with mock.patch.object(P, "next_drill", return_value=None):
            P.tick()
        self.assertIsNone(P._load_active())

    def test_hotkey_switch_that_never_lands_restarts_cs2(self) -> None:
        launched: list[dict] = []
        with mock.patch.object(P, "_launch", lambda t: launched.append(t) or "hotkey"):
            P.start("strafe")
        a = P._load_active()
        a["started"] -= P.SWITCH_GRACE + 1
        P._save_active(a)
        with mock.patch.object(cs2ctl, "quit_cs2", return_value=True), \
                mock.patch.object(P, "_launch", lambda t: launched.append(t) or "launched"):
            P.tick()
        self.assertEqual(launched[-1]["cmd"], "map_workshop 3070244462 aim_botz")
        self.assertEqual(P._load_active()["how"], "relaunched")

    def test_busy_and_abort(self) -> None:
        P.start("strafe")
        with self.assertRaises(P.PracticeError) as cm:
            P.start("dm")
        self.assertEqual(cm.exception.code, "busy")
        P.abort()
        self.assertIsNone(P.live())

    def test_tick_credits_once_verified(self) -> None:
        self.session("strafe", "workshop/3070244462/aim_botz", "casual", 10.5, 5)
        self.longer()  # still short of its full minutes: the session runs on
        with mock.patch.object(P.time, "time", return_value=self.t0 + 600):
            P.tick()  # still on the map: not logged yet, but the lock is paid its minutes so far
        self.assertEqual(L.done(time.strftime("%Y-%m-%d")), set())  # short of all 12: not done yet
        P.tick()  # a minute later: a top-up row with just the new minutes
        P.tick()  # nothing new: no row
        rows = json.loads(L.LEDGER.read_text())["entries"]
        self.assertEqual(len(rows), 2)
        total = P.evidence(P._load_active())["active_min"]
        self.assertEqual(sum(r["detail"]["active_min"] for r in rows), total)

    def test_tick_keeps_a_video_started_at_the_first_rep(self) -> None:
        self.session("strafe", "workshop/3070244462/aim_botz", "casual", 10.5, 5)
        self.longer()
        with mock.patch.object(P.recording, "follow", lambda a: a.update(video=1.0) or True):
            P.tick()
        self.assertEqual(P._load_active()["video"], 1.0)

    def test_minutes_after_verify_are_topped_up(self) -> None:
        self.session("strafe", "workshop/3070244462/aim_botz", "casual", 10.5, 5)
        self.longer()
        P.tick()
        first = json.loads(L.LEDGER.read_text())["entries"]
        ev = P.evidence(P._load_active())  # then five more minutes of play:
        P._credit(P._load_active(), {**ev, "active_min": ev["active_min"] + 5})
        rows = json.loads(L.LEDGER.read_text())["entries"]
        self.assertEqual(len(rows), len(first) + 1)
        self.assertEqual(sum(r["detail"]["active_min"] for r in rows), ev["active_min"] + 5)
        P._credit(P._load_active(), {**ev, "active_min": ev["active_min"] + 5})  # nothing new: no row
        self.assertEqual(len(json.loads(L.LEDGER.read_text())["entries"]), len(rows))

    def test_match_counts_in_competitive_and_logs_no_score(self) -> None:
        self.t0 = time.time() - 1400
        self.session("match", "de_mirage", "competitive", 21, 3)
        out = P.finish()
        self.assertIsNone(out["logged"])
        self.assertIsNone(P.live())
        rows = json.loads(L.LEDGER.read_text())["entries"]
        self.assertEqual([r["detail"]["drill"] for r in rows], ["match"])
        self.assertGreaterEqual(rows[0]["detail"]["active_min"], 17)
        self.assertEqual(G.load_tracker()["sessions"], [])
        self.assertEqual(self.video, ["start", "stop"])

    def test_match_in_deathmatch_does_not_count(self) -> None:
        self.t0 = time.time() - 1400
        self.session("match", "de_mirage", "deathmatch", 21, 3)
        self.assertEqual(self.refused().code, "unverified")

    def test_forged_row_is_ignored(self) -> None:
        self.session("strafe", "workshop/3070244462/aim_botz", "casual", 10.5, 5)
        P.finish()
        data = json.loads(L.LEDGER.read_text())
        data["entries"][0]["detail"]["drill"] = "dm"
        L.LEDGER.write_text(json.dumps(data))
        self.assertEqual(L.done(time.strftime("%Y-%m-%d")), set())

    # ---- his own ranked match: a match session opens itself (kuhy, 2026-12-18: "a + b please")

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
        with mock.patch.object(P, "_last_end", lambda: time.time() + 1):
            self.assertIsNone(self.arrive("de_nuke"))  # a session ended after he got there

    def test_the_last_end_is_the_history_line(self) -> None:
        self.assertEqual(P._last_end(), 0.0)
        P.history.HISTORY.write_text("{}\n")
        self.assertGreater(P._last_end(), 0)


if __name__ == "__main__":
    unittest.main()
