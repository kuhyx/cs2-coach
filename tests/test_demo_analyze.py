"""coach.analyze: per-match metrics from a (mocked) demoparser2 parser."""
from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import pandas as pd

from coach import analyze as A

ME, MATE, E1, E2 = "76561190000000001", "76561190000000002", "76561190000000011", "76561190000000012"
TEAM = {ME: 3, MATE: 3, E1: 2, E2: 2}
NAMES = {ME: "kuhy", MATE: "mate", E1: "e1", E2: "e2"}


def death(tick, rnd, att, vic, weapon="ak47", hs=False, assister=None, place=None, warm=False) -> dict:
    return {"tick": tick, "total_rounds_played": rnd, "is_warmup_period": warm,
            "attacker_steamid": att, "attacker_name": NAMES.get(att), "attacker_team_num": TEAM.get(att),
            "user_steamid": vic, "user_name": NAMES[vic], "user_team_num": TEAM[vic], "assister_steamid": assister,
            "weapon": weapon, "headshot": hs, "user_last_place_name": place, "attacker_last_place_name": "CT",
            "user_X": 0.0, "user_Y": 0.0, "user_Z": 1.0, "user_yaw": 10.0, "user_pitch": 0.0,
            "attacker_X": 500.0, "attacker_Y": 0.0, "attacker_Z": 1.0, "attacker_yaw": 180.0, "attacker_pitch": 0.0}


DEATHS = [
    death(10, 0, E1, ME, warm=True),                       # warmup: ignored
    death(900, 0, E1, MATE, place="Mid"),                  # opening, neither mine
    death(1000, 0, ME, E1, hs=True, assister=MATE),        # trade kill (E1 just killed MATE)
    death(2000, 1, ME, E2, weapon="m4a1", assister="0"),   # opening won
    death(2100, 1, E1, ME, weapon="awp", place="Mid"),     # lost duel, traded below
    death(2200, 1, MATE, E1, assister=ME + ".0"),          # the trade; my assist
    death(3000, 2, E2, ME, place="Ramp"),                  # opening lost, untraded next to MATE
    death(4000, 3, None, ME, weapon="world", place="Ramp"),
    death(5000, 4, ME, MATE),                              # team kill: not a kill
    death(5100, 4, MATE, ME, place="Ramp"),                # team-killed: not a lost duel
    death(6000, 5, E2, ME, weapon="hegrenade", place="Mid"),
    death(7000, 6, E1, ME),                                # killer position missing (None)
    death(8000, 7, E1, ME, place="Jungle"),                # killer position NaN
    death(9000, 8, ME, ME, weapon="world", place="Jungle"),  # suicide
]


def deaths_df() -> pd.DataFrame:
    df = pd.DataFrame(DEATHS)
    df["attacker_X"] = df["attacker_X"].astype(object)
    df.loc[df.tick == 7000, "attacker_X"] = None
    df.loc[df.tick == 8000, "attacker_Z"] = float("nan")
    return df


def hurt(tick, rnd, att, vic, dmg, health, weapon="ak47") -> dict:
    return {"tick": tick, "total_rounds_played": rnd, "is_warmup_period": False, "attacker_steamid": att,
            "user_steamid": vic, "attacker_team_num": TEAM[att], "user_team_num": TEAM[vic],
            "dmg_health": dmg, "health": health, "weapon": weapon}


HURTS = [hurt(995, 0, ME, E1, 100, 0), hurt(990, 0, ME, E1, 60, 40),  # second hit capped at the 40 left
         hurt(1990, 1, ME, E2, 30, 70, "hegrenade"), hurt(2050, 1, E1, ME, 50, 50), hurt(4990, 4, ME, MATE, 20, 80)]


def fire(tick, who, weapon, vx=0.0, vy=0.0) -> dict:
    return {"tick": tick, "total_rounds_played": 0, "is_warmup_period": False, "user_steamid": who,
            "user_team_num": TEAM[who], "weapon": weapon, "user_velocity_X": vx, "user_velocity_Y": vy}


FIRES = [fire(110, ME, "weapon_ak47"), fire(100, ME, "weapon_ak47", 200.0),  # moving first shot, then a still one
         fire(500, ME, "weapon_ak47", 10.0, 10.0), fire(600, ME, "weapon_knife", 250.0),
         fire(700, ME, "weapon_hegrenade", 250.0), fire(900, ME, "weapon_newgun", 70.0),  # under 230 * 0.34
         fire(100, E1, "weapon_ak47", 250.0), fire(300, MATE, "weapon_m4a1")]


def blind(att, vic, dur) -> dict:
    return {"tick": 1, "total_rounds_played": 0, "is_warmup_period": False, "attacker_steamid": att,
            "user_steamid": vic, "attacker_team_num": TEAM[att], "user_team_num": TEAM[vic], "blind_duration": dur}


BLINDS = [blind(ME, E1, 2.0), blind(ME, E2, 0.5), blind(ME, MATE, 3.0), blind(ME, ME, 3.0), blind(E1, ME, 2.0)]


def positions(ticks: list[int]) -> pd.DataFrame:
    rows = []
    for t in ticks:
        near = t + 1 in (2100, 3000)
        rows += [{"tick": t, "steamid": int(ME), "X": 0.0, "Y": 0.0, "team_num": 3, "is_alive": True,
                  "active_weapon_name": "Flashbang" if t + 1 == 6000 else "AK-47"},
                 {"tick": t, "steamid": int(MATE), "X": 100.0 if near else 2000.0, "Y": 0.0, "team_num": 3,
                  "is_alive": t + 1 != 5100},
                 {"tick": t, "steamid": int(E1), "X": 10.0, "Y": 0.0, "team_num": 2, "is_alive": True,
                  "approximate_spotted_by": [int(MATE)] if 7000 <= t <= 7010 else []}]  # the mate saw E1 as he killed him (7000)
    return pd.DataFrame(rows)


class FakeParser:
    def __init__(self, path: str) -> None:
        self.path = path
        self.events = {"player_death": deaths_df(), "player_hurt": pd.DataFrame(HURTS),
                       "weapon_fire": pd.DataFrame(FIRES), "player_blind": pd.DataFrame(BLINDS),
                       "round_end": pd.DataFrame({"tick": range(11), "is_warmup_period": [True] + [False] * 10})}
        self.tick_calls: list = []

    def parse_header(self) -> dict:
        return {"map_name": "de_mirage"}

    def parse_event(self, name: str, player=None, other=None) -> pd.DataFrame:
        return self.events[name].copy()

    def parse_events(self, names, other=None) -> list:
        self.events_asked = names
        return []  # demoparser2 leaves out events the demo lacks

    def parse_ticks(self, fields, ticks=None, players=None) -> pd.DataFrame:  # no inventory: every grenade NaN
        self.tick_calls.append((fields, ticks))
        return positions(ticks)


class AnalyzeTest(unittest.TestCase):
    def setUp(self) -> None:  # not his reports, nor his plan
        for k, v in (("MATCHES", Path(tempfile.mkdtemp())), ("drill", lambda *a: "peeks")):
            p = mock.patch.object(A.matchflags, k, v)
            p.start()
            self.addCleanup(p.stop)

    def run_analyze(self, player: str, found: list | None = None) -> tuple[dict, mock.Mock, list]:
        self.made: list[FakeParser] = []
        made = self.made

        def factory(path: str) -> FakeParser:
            made.append(FakeParser(path))
            return made[-1]

        with mock.patch.object(A, "DemoParser", side_effect=factory), \
                mock.patch.object(A, "add_traces") as traces, \
                mock.patch.object(A.throws, "find", return_value=found or [{"nade": "smokegrenade"}]) as self.find, \
                mock.patch.object(A.throws, "targets") as self.targets, \
                mock.patch.object(A.roundpaths, "paths", return_value=[{"round": 0}]) as self.paths:
            res = A.analyze(Path("/nowhere/match1.dem"), player)
        self.assertEqual(made[0].path, "/nowhere/match1.dem")
        return res, traces, made[0].tick_calls

    def test_metrics(self) -> None:
        r, traces, tick_calls = self.run_analyze(ME)
        self.assertEqual((r["demo"], r["map"], r["player"], r["name"], r["rounds"]),
                         ("match1.dem", "de_mirage", ME, "kuhy", 10))
        self.assertEqual((r["kills"], r["deaths"], r["assists"], r["kd"], r["hs_pct"]), (2, 8, 1, 0.25, 50.0))
        self.assertEqual((r["adr"], r["util_dmg_per_round"]), (13.0, 3.0))
        self.assertEqual((r["opening_win"], r["opening_loss"], r["opening_win_pct"]), (2, 4, 33.3))
        self.assertEqual((r["trade_kills"], r["deaths_traded_pct"]), (1, 12.5))
        self.assertEqual((r["untraded_deaths_with_team"], r["isolated_deaths"]), (1, 6))
        self.assertEqual((r["shots"], r["moving_shots_pct"], r["first_shots"], r["moving_first_shots_pct"]),
                         (4, 25.0, 3, 33.3))
        self.assertEqual((r["enemies_flashed_per_round"], r["team_flashes"]), (0.1, 1))
        self.assertEqual(r["death_places"], {"Ramp": 3, "Mid": 2, "Jungle": 2})
        self.assertEqual(tick_calls[0][1], [2099, 2999, 3999, 5099, 5999, 6999, 7999, 8999])
        self.assertEqual({f["death_tick"]: f.get("mate_saw", "-") for f in r["flagged_rounds"]},
                         {4000: "-", 6000: None, 7000: 0.0, 8000: None, 3000: None})  # the world's kill: no sight read
        self.assertEqual({f["death_tick"] for f in r["flagged_rounds"] if f["in_hand"] == "Flashbang"}, {6000})

        # every death in one kind; the leak (dying alone) first, then the other kinds
        self.assertEqual([(f["round"], f["death_tick"], f["place"], f["kind"], f["leak"]) for f in r["flagged_rounds"]],
                         [(4, 4000, "Ramp", "alone", True), (6, 6000, "Mid", "alone", True), (7, 7000, None, "alone", True),
                          (8, 8000, "Jungle", "alone", True), (3, 3000, "Ramp", "spot", False)])
        self.assertEqual(r["flagged_rounds"][0]["cmd"], "demo_gototick 3680")
        self.assertEqual(r["death_kinds"], {"alone": 4, "other": 3, "spot": 1})
        self.assertEqual(r["economy"], [])  # no buytime_ended in the fake: no buys read
        self.assertEqual((r["leak"]["kind"], r["leak"]["count"], r["leak"]["of"]), ("alone", 4, 8))
        self.assertEqual(tick_calls[0][0], A.deathctx.FIELDS)

        duels = r["lost_duels"]
        self.assertEqual([(d["tick"], d["killer"], d["weapon"]) for d in duels], [(2100, E1, "awp"), (3000, E2, "ak47")])
        self.assertEqual(duels[0]["me"], {"x": 0.0, "y": 0.0, "z": 1.0, "yaw": 10.0, "pitch": 0.0, "place": "Mid"})
        self.assertEqual(duels[0]["enemy"]["x"], 500.0)
        self.assertEqual((duels[0]["round"], duels[0]["headshot"]), (1, False))
        _parser, passed, player, fires, _hurts = traces.call_args.args
        self.assertIs(passed, duels)
        self.assertEqual(player, ME)
        self.assertEqual(len(fires), len(FIRES))
        self.assertEqual(r["kill_weapons"], {"ak47": 1, "m4a1": 1})
        self.assertEqual(r["first_shot_weapons"], {"ak47": 2, "newgun": 1})
        self.assertEqual((r["throws"], r["paths"]), ([{"nade": "smokegrenade"}], [{"round": 0}]))
        self.assertIn("round_freeze_end", self.made[0].events_asked)
        extra, fired, who = self.find.call_args.args
        self.assertEqual((extra, len(fired), who), ({}, len(FIRES), ME))
        parser, who, freeze, ends = self.paths.call_args.args
        self.assertEqual((parser, who, freeze, len(ends)), (self.made[0], ME, None, 10))
        json.dumps(r, default=str)  # what --save / ingest write

    def test_minutes_run_to_the_last_round_end(self) -> None:
        self.assertEqual(self.run_analyze(ME)[0]["minutes"], 0)  # the fake's rounds end by tick 10
        orig = FakeParser.parse_event
        for ticks, want in (([64 * 60 * 5, 64 * 60 * 27 + 1000], 27), ([], 0)):
            ends = pd.DataFrame({"tick": ticks, "is_warmup_period": [False] * len(ticks)}, dtype=int)

            def event(fake, name, player=None, other=None, ends=ends):
                return ends.copy() if name == "round_end" else orig(fake, name, player, other)

            with mock.patch.object(FakeParser, "parse_event", event):
                self.assertEqual(self.run_analyze(ME)[0]["minutes"], want)

    def test_utility_throws_get_their_targets(self) -> None:
        flash = {"nade": "flashbang", "side": "CT", "tick": 1000, "air_s": 1.5, "land": [1.0, 2.0, 3.0]}
        r, _, tick_calls = self.run_analyze(ME, [flash])
        self.assertEqual(tick_calls[-1], (A.throws.TICK_PROPS, [1096]))
        out, pos, blinds, hurts, who = self.targets.call_args.args
        self.assertEqual((out, r["throws"], who), ([flash], [flash], ME))
        self.assertEqual(set(pos.steamid), {ME, MATE, E1})   # steamids mapped like the events'
        self.assertEqual((len(blinds), len(hurts)), (len(BLINDS), len(HURTS)))
        self.targets.reset_mock()
        self.run_analyze(ME)
        self.targets.assert_not_called()   # a smoke only: no ticks to parse

    def test_other_player(self) -> None:
        r, _, _ = self.run_analyze(MATE)
        self.assertEqual((r["name"], r["kills"], r["deaths"], r["assists"]), ("mate", 1, 2, 1))
        self.assertEqual((r["shots"], r["moving_shots_pct"], r["moving_first_shots_pct"]), (1, 0.0, 0.0))
        self.assertEqual(r["death_places"], {"Mid": 1})

    def test_player_with_no_gun_shot(self) -> None:
        r, _, _ = self.run_analyze(E2)  # fired nothing: no shot metrics, no crash (was a TypeError)
        self.assertEqual((r["name"], r["shots"]), ("e2", 0))

    def test_unknown_player(self) -> None:
        with self.assertRaises(SystemExit) as cm:
            self.run_analyze("76561190000000099")
        self.assertIn("not found in match1.dem", str(cm.exception))


class HelpersTest(unittest.TestCase):
    def test_sid(self) -> None:
        self.assertEqual(A._sid(ME), ME)
        self.assertEqual(A._sid(ME + ".0"), ME)
        self.assertEqual(A._sid(76561190000000001), ME)
        for v in (None, float("nan"), "", "0", "nan", "None", 0):
            self.assertIsNone(A._sid(v), v)

    def test_live(self) -> None:
        df = pd.DataFrame({"a": [1, 2]})
        self.assertIs(A._live(df), df)
        self.assertEqual(list(A._live(pd.DataFrame({"a": [1, 2], "is_warmup_period": [True, False]})).a), [2])
        empty = A._live([])  # demoparser2's [] for an event a drill demo lacks
        self.assertTrue(empty.empty)
        self.assertEqual(list(empty.columns), A.NO_EVENT)


class MainTest(unittest.TestCase):
    def setUp(self) -> None:
        self.matches = Path(tempfile.mkdtemp()) / "reports" / "matches"
        p = mock.patch.object(A, "MATCHES", self.matches)
        p.start()
        self.addCleanup(p.stop)

    def main(self, *argv: str, sid: str | None = None) -> tuple[mock.Mock, str]:
        buf = io.StringIO()
        with mock.patch("sys.argv", ["analyze", *argv]), mock.patch.object(A, "steamid64", return_value=sid), \
                mock.patch.object(A, "analyze", return_value={"kills": 3}) as an, redirect_stdout(buf):
            A.main()
        return an, buf.getvalue()

    def test_explicit_player_and_save(self) -> None:
        an, out = self.main("/x/m1.dem", "--player", ME, "--save")
        an.assert_called_once_with(Path("/x/m1.dem"), ME)
        self.assertEqual(json.loads(out), {"kills": 3})
        self.assertEqual(json.loads((self.matches / "m1.json").read_text()), {"kills": 3})

    def test_logged_in_player_no_save(self) -> None:
        an, _ = self.main("/x/m1.dem", sid="765")
        an.assert_called_once_with(Path("/x/m1.dem"), "765")
        self.assertFalse(self.matches.exists())

    def test_no_player(self) -> None:
        with self.assertRaises(SystemExit) as cm:
            self.main("/x/m1.dem")
        self.assertIn("no --player", str(cm.exception))


if __name__ == "__main__":
    unittest.main()
