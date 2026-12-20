"""coach.peekreplay (spot export, weapon names, results) and coach.peekserver (launch args)."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from coach import peekreplay, peekserver, serverdrills


def frames(n: int = 5, off_until: float = -0.25) -> list[dict]:
    """Killer at the origin; me to the +x side. He looks away (yaw 90) until `off_until`, then at me."""
    out = []
    for i in range(n):
        t = round(-1.0 + i * 0.25, 3)
        out.append({"t": t, "me": [500.0, 0.0, 0.0, 180.0, 1.0],
                    "killer": [float(i * 10), 0.0, 64.0, 90.0 if t < off_until else 0.0, 2.0]})
    return out


def duel(mine: str, theirs: str, rnd: int, traced: bool = True) -> dict:
    d = {"round": rnd, "tick": rnd * 100, "weapon": "ak47", "headshot": True, "killer": "7656",
         "me": {"x": 1.0, "y": 2.0, "z": 3.0, "yaw": 0.0, "pitch": 0.0, "place": mine},
         "enemy": {"x": 9.0, "y": 9.0, "z": 9.0, "yaw": 0.0, "pitch": 0.0, "place": theirs}}
    if traced:
        d["trace"] = {"me": {"weapon": "M4A1-S", "health": 77, "armor": 100, "helmet": True},
                      "killer": {"weapon": "SG 553", "health": 100, "armor": 0, "helmet": False},
                      "frames": frames(), "killer_shots": [-0.25, 0.0], "my_shots": [-0.5]}
    return d


MATCHES = [
    {"map": "de_dust2", "lost_duels": [duel("UpperTunnel", "TunnelStairs", 1), duel("LongA", "LongDoors", 2)]},
    {"map": "de_dust2", "lost_duels": [duel("UpperTunnel", "TunnelStairs", 3)]},
    {"map": "de_mirage", "lost_duels": [duel("Ladder", "Middle", 1, traced=False)]},
]


class WeaponTest(unittest.TestCase):
    def test_display_names_and_classnames(self) -> None:
        for name, want in [("AK-47", "weapon_ak47"), ("SG 553", "weapon_sg556"), ("M4A1-S", "weapon_m4a1_silencer"),
                           ("M4A4", "weapon_m4a1"), ("USP-S", "weapon_usp_silencer"), ("Dual Berettas", "weapon_elite"),
                           ("CZ75-Auto", "weapon_cz75a"), ("usp_silencer", "weapon_usp_silencer"),
                           ("weapon_awp", "weapon_awp"), ("Desert Eagle", "weapon_deagle")]:
            self.assertEqual(peekreplay.classname(name), want, name)

    def test_knives_and_unknowns_are_none(self) -> None:
        for name in ("knife_t", "HE Grenade", "", None, "C4 Explosive"):
            self.assertIsNone(peekreplay.classname(name))

    def test_place_names_read_as_words(self) -> None:
        self.assertEqual(peekreplay.pretty("UpperTunnel"), "Upper Tunnel")
        self.assertEqual(peekreplay.pretty(None), "?")


class ExportTest(unittest.TestCase):
    def test_a_duel_lost_while_moving_is_a_swing_spot(self) -> None:
        d = duel("LongA", "LongDoors", 4)
        for i, f in enumerate(d["trace"]["frames"]):
            f["me"][0] = 500.0 + i * 50.0  # 200 u/s, his shot at -0.5: over the m4's limit
        (top,) = peekreplay.spots([{"map": "de_dust2", "lost_duels": [d]}])["de_dust2"]
        self.assertEqual(top["swing"], 200.0)
        self.assertNotIn("swing", peekreplay.spots(MATCHES)["de_dust2"][0])  # a still shot: a plain spot

    def test_traced_spots_most_deaths_first(self) -> None:
        s = peekreplay.spots(MATCHES)
        self.assertEqual(list(s), ["de_dust2"])  # mirage has no trace yet
        top = s["de_dust2"][0]
        self.assertEqual((top["label"], top["count"]), ("Upper Tunnel vs Tunnel Stairs", 2))
        self.assertEqual(top["me"], {"weapon": "weapon_m4a1_silencer", "health": 77, "armor": 100, "helmet": True,
                                     "pos": [500.0, 0.0, 0.0], "ang": [1.0, 180.0], "nades": []})
        self.assertEqual(top["killer"]["weapon"], "weapon_sg556")
        self.assertEqual(top["frames"][0], [-1.0, 0.0, 0.0, 64.0, 90.0, 2.0])
        self.assertEqual(top["me_frames"][0], [-1.0, 500.0, 0.0, 0.0, 180.0, 1.0])  # my path, for the self-test
        self.assertEqual(top["engage_t"], -0.25)

    def test_no_killer_gun_falls_back_to_the_kill_weapon(self) -> None:
        d = duel("A", "B", 1)
        d["trace"]["killer"]["weapon"] = None
        s = peekreplay.spots([{"map": "de_nuke", "lost_duels": [d]}])
        self.assertEqual(s["de_nuke"][0]["killer"]["weapon"], "weapon_ak47")

    def test_reaction_is_the_flick_or_fast_when_he_held_the_angle(self) -> None:
        self.assertEqual(peekreplay.reaction(frames(off_until=0.0), 0.0), 0.25)  # last off frame -0.25
        self.assertEqual(peekreplay.reaction(frames(off_until=-0.25), 0.0), 0.5)
        self.assertEqual(peekreplay.reaction(frames(off_until=-0.5), 0.0), peekreplay.REACT_MAX)  # 0.75, capped
        self.assertEqual(peekreplay.reaction(frames(off_until=-9), 0.0), peekreplay.REACT_MIN)  # held the angle

    def test_write_and_session_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out, srv = Path(tmp) / "peeks", Path(tmp) / "srv"
            files = peekreplay.write(MATCHES, out)
            self.assertEqual([f.name for f in files], ["replay_de_dust2.json"])
            self.assertIn("css_peek_again", (out / "cs2coach_peekreplay.cfg").read_text())
            self.assertEqual(peekreplay.replay_maps(["de_mirage", "de_dust2"], out), ["de_dust2"])
            (srv).mkdir()
            (srv / "ready.json").write_text('{"session": "old"}')
            f = serverdrills.write_session("peeks", "de_dust2", "s1", 10, dest=srv, folder=out)
            body = json.loads(f.read_text())
            self.assertEqual((body["id"], body["map"], body["minutes"], body["wins_needed"], len(body["spots"])),
                             ("s1", "de_dust2", 10, 2, 2))
            self.assertNotIn("test", body)
            self.assertEqual({sp["limit"] for sp in body["spots"]} - {peekreplay.limit(sp["me"]["weapon"]) for sp in body["spots"]}, set())
            self.assertTrue(all(sp["limit"] > 0 for sp in body["spots"]))
            self.assertEqual([sp["nades"] for sp in body["spots"]], [sp["me"].get("nades", []) for sp in body["spots"]])  # Spot.Nades
            self.assertFalse(serverdrills.ready("peeks", "s1", srv))  # the old ready file is gone
            (srv / "ready.json").write_text('{"session": "s1", "map": "de_dust2"}')
            self.assertTrue(serverdrills.ready("peeks", "s1", srv))


def rep(t: float, won: bool, head: bool | None, sid: str = "s1") -> dict:
    return {"t": t, "session": sid, "result": "won" if won else "lost", "won": won, "head_first": head}


class ScoreTest(unittest.TestCase):
    def test_rows_of_this_session_only(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            lines = [rep(1, True, True), rep(2, False, None, sid="other"), "not json", rep(3, False, False)]
            (Path(tmp) / "results.jsonl").write_text("\n".join(x if isinstance(x, str) else json.dumps(x) for x in lines))
            self.assertEqual([r["t"] for r in serverdrills.rows("peeks", "s1", Path(tmp))], [1, 3])

    def test_win_and_head_first_percent(self) -> None:
        rs = [rep(i, i % 2 == 0, i % 4 == 0 if i < 10 else None) for i in range(12)]
        g = peekreplay.score(rs)
        self.assertEqual((g["reps"], g["won"], g["won_pct"]), (12, 6, 50.0))
        self.assertEqual((g["peeks"], g["head_first"], g["hit_head_pct"], g["head_first_pct"]), (10, 3, 30.0, 25.0))
        self.assertFalse(g["complete"])

    def test_no_hit_reps_count_against_the_gate(self) -> None:
        # Session 1797519465: 26 reps, 19 with a hit, 13 of them head first; 6 timeouts and 1 loss, no hit.
        rs = [rep(i, True, i < 13) for i in range(18)] + [rep(18, False, False), rep(19, False, None)]
        rs += [{**rep(20 + i, False, None), "result": "timeout"} for i in range(6)]
        g = peekreplay.score(rs)
        self.assertEqual((g["reps"], g["peeks"], g["hit_head_pct"], g["head_first_pct"]), (26, 19, 68.4, 50.0))
        away = {**rep(30, False, None), "result": "timeout_afk"}  # a menu or AFK: no rep at all
        g = peekreplay.score(rs + [away])
        self.assertEqual((g["reps"], g["away"], g["won_pct"], g["head_first_pct"]), (26, 1, 69.2, 50.0))

    def test_few_reps_score_only_once_complete(self) -> None:
        rs = [rep(1, True, True), rep(2, True, False)]
        self.assertIsNone(peekreplay.score(rs)["head_first_pct"])
        done = rs + [{"t": 3, "session": "s1", "event": "complete", "cleared": 1, "spots": 1}]
        g = peekreplay.score(done)
        self.assertEqual((g["head_first_pct"], g["complete"], g["cleared"], g["ended_t"]), (50.0, True, 1, 3))

    def test_time_up_scores_what_there_is(self) -> None:
        up = {"t": 9, "session": "s1", "event": "timeup", "cleared": 0, "spots": 2}
        g = peekreplay.score([rep(1, False, False), rep(2, True, True), up])
        self.assertEqual((g["head_first_pct"], g["complete"], g["ended"]), (50.0, False, "timeup"))
        g = peekreplay.score([rep(1, False, None), up])  # never hit him
        self.assertEqual((g["head_first_pct"], g["hit_head_pct"]), (0.0, None))
        self.assertIsNone(peekreplay.score([up])["head_first_pct"])  # no rep at all

    def test_a_moving_first_shot_is_not_head_first_and_moving_pct_holds_the_gate(self) -> None:
        def shot(t: float, head: bool | None, stop: str) -> dict:
            return {**rep(t, head is not None, head), "speed": 120.0 if stop == "moving" else 5.0, "limit": 73.1,
                    "moving": stop == "moving", "stop": stop}
        rs = [shot(i, True, "counter") for i in range(9)] + [shot(9, True, "moving"), shot(10, True, "moving")]
        g = peekreplay.score(rs)
        self.assertEqual((g["head_first"], g["head_first_pct"], g["hit_head_pct"]), (9, 59.0, 100.0))  # 81.8 %, capped
        self.assertEqual((g["shots"], g["moving"], g["moving_pct"]), (11, 2, 18.2))
        self.assertEqual(g["stops"], {"counter": 9, "release": 0, "still": 0, "moving": 2})
        rs += [shot(11 + i, False, "release") for i in range(9)] + [shot(20, None, "still")]  # 2 of 21 moving: no cap
        g = peekreplay.score(rs)
        self.assertEqual((g["head_first_pct"], g["moving_pct"], g["stops"]["release"]), (42.9, 9.5, 9))
        self.assertEqual(peekreplay.score(rs[:10])["head_first_pct"], 90.0)  # 1 of 10 moving: within the gate
        self.assertIsNone(peekreplay.score(rs[:3])["moving_pct"])  # too few reps, no end yet
        self.assertEqual(peekreplay.score([rep(1, True, True)] * 10)["moving_pct"], None)  # rows from before the stop

    def test_limit_is_the_guns_accurate_speed(self) -> None:
        self.assertEqual((peekreplay.limit("weapon_ak47"), peekreplay.limit("weapon_cz75a"), peekreplay.limit("weapon_x")),
                         (73.1, 81.6, 78.2))

    def test_reps_outside_the_drill_windows_do_not_count(self) -> None:
        rs = [rep(100, True, True), rep(500, False, False)]
        self.assertEqual(peekreplay.score(rs, [(90, 200)])["reps"], 1)


class ServerTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p = mock.patch.object(peekserver, "SECRET", Path(tmp.name) / "peekserver.secret")
        p.start()
        self.addCleanup(p.stop)

    def test_args_dedicated_insecure_loopback(self) -> None:
        a = peekserver.args("de_dust2")
        self.assertTrue(a[0].endswith("/game/bin/linuxsteamrt64/cs2-peeksrv"))  # not "cs2": pgrep -x cs2 is the client
        for flag in ("-dedicated", "-insecure"):
            self.assertIn(flag, a)
        self.assertEqual(a[a.index("+ip") + 1], "127.0.0.1")
        self.assertEqual(a[a.index("+sv_password") + 1], peekserver.password())
        self.assertEqual(a[a.index("-port") + 1], str(peekserver.PORT))
        self.assertEqual(a[a.index("+sv_lan") + 1], "1")
        self.assertEqual(a[a.index("+sv_hibernate_when_empty") + 1], "0")  # else the plugin's timers sleep
        self.assertEqual(a[-2:], ["+map", "de_dust2"])

    def test_unit_is_its_own_systemd_service(self) -> None:
        c = peekserver.unit_command("de_dust2")
        self.assertEqual(c[:3], ["systemd-run", "--user", f"--unit={peekserver.UNIT}"])
        self.assertIn("--collect", c)
        game = peekserver.server_root() / "game"
        self.assertIn(f"--working-directory={game}", c)  # else Metamod crashes the server
        self.assertIn(f"--setenv=LD_LIBRARY_PATH={game}/bin/linuxsteamrt64", c)
        self.assertFalse(set(peekserver.IDLE) & set(c))  # a drill server runs at full speed
        idle = peekserver.unit_command("de_dust2", idle=True)
        self.assertEqual(idle, c[:c.index(str(peekserver.binary()))] + peekserver.IDLE + peekserver.args("de_dust2"))

    def test_password_is_made_once_and_private(self) -> None:
        pw = peekserver.password()
        self.assertEqual(len(pw), 16)
        self.assertEqual(peekserver.password(), pw)
        self.assertEqual(peekserver.SECRET.stat().st_mode & 0o777, 0o600)
        self.assertEqual(peekserver.connect_cmd(), f"password {pw}; connect 127.0.0.1:{peekserver.PORT}")

    def test_buildid_and_current(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            acf = Path(tmp) / "appmanifest_730.acf"
            acf.write_text('"AppState"\n{\n\t"appid"\t\t"730"\n\t"buildid"\t\t"21212121"\n}\n')
            self.assertEqual(peekserver.buildid(acf), "21212121")
            self.assertIsNone(peekserver.buildid(Path(tmp) / "missing.acf"))

    def test_stop_without_mark_does_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(peekserver, "MARK", Path(tmp) / "m.json"), \
                mock.patch.object(peekserver.subprocess, "run") as run:
            peekserver.stop()
            run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
