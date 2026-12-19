"""coach.peektest: the replayed peek drill's self-test (spots a bot can win, the session it plays, its checks)."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from coach import peekexpose, peekleash, peekmiss, peekpistol, peekreplay, peektest, serverdrills

S = dict(zip(("hp", "armor"), peektest.STURDY))


def spot(weapon: str, health: int | None, label: str = "") -> dict:
    return {"label": label, "me": {"weapon": weapon}, "killer": {"health": health}}


def rep(spot_no: int, result: str, lap: int = 1, head: bool | None = None, **kw) -> dict:
    won = result in ("won", peekreplay.WON_MOVING, peekexpose.WON_EXPOSED)
    shot = {} if result in peekreplay.AWAY else {"shots": 2, "speed": 20.0, "limit": 73.1, "moving": False, "stop": "counter", "dist": 600.0, "tap_gap_ms": 450}
    gt = {"rep_gt": 10.0, "shot_gt": 11.5, "sight_gt": 11.0, "sight_at": [1.0, 2.0, 3.0], "sight": "trace",
          "leash_u": 48.0, "bot_off": 30.5, "dmg_dealt": 127 if won else 0, "bot_hp_end": 0 if won else 100,
          "saw_t": 0.9, "first_shot_t": 1.5 if shot else None, "bot_first_shot_t": 1.3,
          "varied": False, "jitter_s": 0.0, "hold_s": 0.0, "react_s": 0.3}  # the replay's own timing (coach.peekjitter)
    idle = {"idle": 0, "idle_fired": 0, "idle_armed": False}  # a held pause before it (coach.safety)
    gun = {"swapped": False, "rearms": 0, "off_gun": None, "rearm_s": None, "bot_hp_after": None, "followup_s": None,
           "exposed_s": None, "miss_to_cover_s": None}
    return {"spot": spot_no, "lap": lap, "result": result, "won": won, **S, **shot, **gt, **idle, **gun,
            **({"head_first": head, "counted": head is True} if won else {"counted": False}), **kw}


SPRAY = rep(2, "spray_miss", my_hits=0, shots=8)
# lap 1: spot 1 afk, body-first, then head-first; spot 2 a no-hit spray (a loss), then head-first. lap 2 (2 in a row): only spot 1
LAP1 = [{**rep(1, "timeout_afk", hp=1, armor=0, away=["idle"], away_s=4.0)}, rep(1, "won", head=False, engage="saw you",
        away=["idle"], away_s=13.1, idle=1), rep(1, "won", head=True, run=2), SPRAY, rep(2, "won", head=True)]  # missed: again (2/3)
V = {"varied": True, "jitter_s": -0.31, "hold_s": 0.62, "react_s": 0.274}  # a spot with a counted win (coach.peekjitter)
MOVED = rep(1, peekreplay.WON_MOVING, 2, True, counted=False, speed=180.5, moving=True, stop="moving", **V)  # the pushed rep
HINTED = [rep(1, "won", 2, True, counted=False, hint=True)] * 2  # after 2 losses in a row (PeekReplay.Hint.cs)
SPAM = rep(1, peekpistol.SPAM, 2, my_hits=0, tap_gap_ms=104, test_pistol=True, **V)  # the staged pistol rep (a loss)
FOLLOW = {"head_first": True, "bot_hp_after": 3, "test_follow": True}  # the staged no_followup (coach.peekfollow)
EXPOSED = rep(1, peekexpose.WON_EXPOSED, 2, True, counted=False, exposed_s=0.4, test_expose=True)  # the staged AWP rep
STAYED = rep(1, peekmiss.STAYED, 2, my_hits=0, test_miss=True, **V)  # an AWP miss held
SWAP = {"swapped": True, "rearms": 1, "off_gun": "weapon_knife", "rearm_s": 0.11, "test_swap": True}  # the staged swap
LAP2 = [MOVED, rep(1, "won", 2, True, **V), rep(1, "no_followup", 2, **V, **SWAP, **FOLLOW), SPAM, *HINTED, EXPOSED, rep(1, "won", 2, True), STAYED,
        rep(1, "won", 2, True, **V), rep(1, "won", 2, True, **V)]  # 2 losses in a row: the replay's timing until the next counted win


def failed(reps: list[dict]) -> list[str]:
    return [n for n, ok in peektest.checks(reps) if not ok]


class PickTest(unittest.TestCase):
    def test_pick_rifles_first_then_the_nearest_duels(self) -> None:
        def at(weapon: str, metres: float, label: str) -> dict:
            return {**spot(weapon, 10, label), "me_frames": [[0, 0, 0, 0]], "frames": [[0, metres, 0, 0]]}
        ss = [at("weapon_glock", 100, "pistol"), at("weapon_ak47", 600, "near"), at("weapon_m4a1", 300, "close"),
              at("weapon_awp", 1500, "far"), at("weapon_ak47", 1500, "farther rifle")]
        self.assertEqual([s["label"] for s in peektest.pick(ss, 5)], ["close", "near", "far", "farther rifle", "pistol"])
        self.assertEqual(peektest.gap(spot("weapon_ak47", 1)), 0)  # no paths

    def test_stage_puts_the_winnable_spots_in_the_temp_dir_and_the_laps_short(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "src"
            src.mkdir()
            (src / f"replay_{peektest.TEST_MAP}.json").write_text(json.dumps([spot("weapon_glock", 10), spot("weapon_ak47", 90)]))
            with mock.patch.object(peekreplay, "replay_file", lambda mp, folder=src: folder / f"replay_{mp}.json"):
                opts = peektest.stage(Path(tmp), 1)
            self.assertEqual(opts, {"folder": Path(tmp) / "peeks", "wins_needed": 1,
                                    "lap_wins": peektest.TEST_LAP_WINS, "plugin_minutes": peektest.PLUGIN_MINUTES,
                                    "past": []})  # retires nothing (coach.peekpool)
            staged = json.loads((Path(tmp) / "peeks" / f"replay_{peektest.TEST_MAP}.json").read_text())
        self.assertEqual([s["me"]["weapon"] for s in staged], ["weapon_ak47"])

    def test_the_plugin_ends_it_on_its_clock_in_game_time_fast(self) -> None:
        st = serverdrills.DRILLS["peeks"].selftest
        self.assertEqual((st.end, st.minutes, st.timescale), ("timeup", peektest.MINUTES, peektest.TIMESCALE))
        # the plugin's cap on the wall: under the e2e's minute (kuhy: "not longer than 1 minute"); TestCovered ends it sooner
        self.assertLessEqual(peektest.PLUGIN_MINUTES * 60 / peektest.TIMESCALE, 50)


class ChecksTest(unittest.TestCase):
    def test_game_times_for_the_demo_parser(self) -> None:
        unseen = [r | {"sight_gt": None, "sight_at": None} for r in [*LAP1, *LAP2]]
        name = "a rep logs his first sight of the bot by line-of-sight traces (not the radar) and the bot's place then"
        self.assertEqual(failed(unseen), [name])
        self.assertEqual(failed([r | {"sight": "spotted"} for r in [*LAP1, *LAP2]]), [name])
        early = [LAP1[0], LAP1[1] | {"shot_gt": 9.0}, *LAP1[2:], *LAP2]
        self.assertIn("every rep logs its start in game time, one with a shot its first shot's (at or after it)", failed(early))

    def test_a_session_with_a_second_lap_passes_everything(self) -> None:
        self.assertEqual(failed([*LAP1, *LAP2]), [])

    def test_the_first_lap_checks(self) -> None:
        self.assertEqual(failed([*LAP1[:4], {**LAP1[4], "counted": False}, *LAP2]),  # the head-first win not counted
                         ["only head-first or one-shot wins counted, the first shot not moving, no hint", peektest.BLOCKED,
                          "lap 2 came once every spot was cleared, with only the spots that had a miss in lap 1"])
        self.assertIn("a body-first win was not counted: its spot came up again",
                      failed([*LAP1[:2], *LAP1[3:], *LAP2]))  # the spot did not come up again
        self.assertIn("only head-first or one-shot wins counted, the first shot not moving, no hint", failed([LAP1[0], {**LAP1[1], "counted": True}, *LAP1[2:]]))
        self.assertIn("away: the first rep timed out as timeout_afk (no try), the same spot waited for a key, then counted",
                      failed([LAP1[0], {**LAP1[1], "spot": 2}]))
        self.assertEqual(len(peektest.checks([{"won": False}])), 43)
        self.assertFalse(any(ok for n, ok in peektest.checks([{"won": False}]) if "lap" not in n and "no spot" not in n))

    def test_a_body_shot_that_killed_counts_but_only_then(self) -> None:
        awp = rep(2, "won", 1, False, one_shot=True, counted=True)
        self.assertEqual(failed([*LAP1[:3], SPRAY, awp, *LAP2]), [])
        self.assertEqual(failed([*LAP1[:3], SPRAY, {**awp, "counted": False}, *LAP2]),
                         ["only head-first or one-shot wins counted, the first shot not moving, no hint", peektest.BLOCKED,
                          "lap 2 came once every spot was cleared, with only the spots that had a miss in lap 1"])

    def test_the_stop_on_every_rep(self) -> None:
        logged = "every rep with a shot logged his speed at the first shot, the gun's limit and how he stopped"
        told = "moving = his first shot over the gun's limit, and only then was the stop moving"
        moved = peektest.MOVED
        counted = "only head-first or one-shot wins counted, the first shot not moving, no hint"
        self.assertEqual(failed([*LAP1, *LAP2[1:]]), [moved])  # no moving win
        self.assertEqual(failed([*LAP1[:4], {**LAP1[4], "stop": None}, *LAP2]), [logged])  # an old plugin
        self.assertEqual(failed([*LAP1[:4], {**LAP1[4], "speed": 90.0}, *LAP2]), [told])  # over the limit, told counter
        self.assertEqual(failed([*LAP1, {**MOVED, "counted": True}, *LAP2[1:]]), [counted, moved, "later laps by the rule: no spot played on after 2 head-first wins in a row"])
        self.assertEqual(failed([*LAP1, {**MOVED, "speed": None}, *LAP2[1:]]), [logged, told])

    def test_the_killer_on_a_leash_is_read(self) -> None:
        name = "the killer stayed at the duel: every engaged rep logged how far he got, never past the leash"
        self.assertEqual(failed([*LAP1[:1], {**LAP1[1], "bot_off": 300.0}, *LAP1[2:], *LAP2]), [name])  # he got away
        self.assertEqual(failed([*LAP1[:1], {**LAP1[1], "bot_off": None}, *LAP1[2:], *LAP2]), [name])  # an old plugin
        self.assertEqual(failed([*LAP1[:1], {**LAP1[1], "bot_off": 62.0}, *LAP1[2:], *LAP2]), [])  # a tick's step past
        self.assertIn(name, [n for n, ok in peekleash.checks([{**r, "engage": None} for r in LAP1]) if not ok])  # no fight

    def test_the_rep_start_hp_is_read(self) -> None:
        hp = "rep start HP: the away rep at 1 HP, no armor (Game.Fragile, as the real drill), the rest sturdy"
        self.assertEqual(failed([{**LAP1[0], "hp": 100, "armor": 87}, *LAP1[1:], *LAP2]), [hp])  # Fragile did not take
        self.assertEqual(failed([*LAP1[:4], {**LAP1[4], "hp": None}, *LAP2]), [hp])  # no HP read: an old plugin

    def test_no_second_lap_fails_its_checks(self) -> None:
        self.assertEqual([n for n in failed(LAP1) if n.startswith("lap 2") or n.startswith("later")],
                         ["lap 2 came once every spot was cleared, with only the spots that had a miss in lap 1",
                          "lap 2: one head-first win did not clear a spot (2 in a row)",
                          "lap 2: a miss after a head-first win started the spot's run again",
                          "later laps by the rule: no spot played on after 2 head-first wins in a row"])

    def test_more_maps_lap_1_cleared_ends_it(self) -> None:
        lap1 = [LAP1[0], {**MOVED, "lap": 1, "away": ["idle"], "away_s": 13.1}, *LAP1[1:]]  # pushed first (PeekReplay.Stop.cs)
        self.assertEqual([n for n, ok in peektest.checks(lap1, more_maps=True) if not ok], [])
        self.assertEqual([n for n, ok in peektest.checks([*LAP1, *LAP2], more_maps=True) if not ok],
                         ["more maps: lap 1 cleared ended it, no lap 2"])
        self.assertIn("more maps: lap 1 cleared ended it, no lap 2", [n for n, ok in peektest.checks([], more_maps=True) if not ok])
        for name in peektest.MANY_REPS:  # lap 1 may have none: a rep a spot
            self.assertNotIn(name, [n for n, _ in peektest.checks(lap1, more_maps=True)])
            self.assertIn(name, [n for n, _ in peektest.checks(lap1)])
        two = [LAP1[0], {**LAP1[2], "away": ["idle"], "away_s": 4.0, "engage": "saw you", "idle": 1}, LAP1[4]]  # each won at once
        self.assertEqual([n for n, ok in peektest.checks(two, more_maps=True) if not ok], [])

    def test_lap_2_with_a_spot_that_had_no_miss_fails(self) -> None:
        names = failed([*LAP1, rep(3, "won", 2, True)])
        self.assertIn("lap 2 came once every spot was cleared, with only the spots that had a miss in lap 1", names)

    def test_lap_1_with_no_miss_brings_every_spot_into_lap_2(self) -> None:
        clean = [LAP1[0], rep(1, "won", head=True), rep(2, "won", head=True)]  # Progress.NewLap: no miss, all
        name = "lap 2 came once every spot was cleared, with only the spots that had a miss in lap 1"
        self.assertNotIn(name, [n for n, ok in peektest.laps([*clean, rep(1, "won", 2, True), rep(2, "lost", 2)]) if not ok])
        self.assertIn(name, [n for n, ok in peektest.laps([*clean, rep(3, "won", 2, True)]) if not ok])

    def test_lap_2_before_a_spot_was_cleared_fails(self) -> None:
        names = failed([*LAP1[:4], *LAP2])  # spot 2 never cleared in lap 1
        self.assertIn("lap 2 came once every spot was cleared, with only the spots that had a miss in lap 1", names)

    def test_a_spot_played_on_after_its_run_was_full_fails(self) -> None:
        names = failed([*LAP1, *LAP2, rep(1, "won", 2, True)])
        self.assertEqual([n for n in names if n.startswith("later")],
                         ["later laps by the rule: no spot played on after 2 head-first wins in a row"])

    def test_one_win_clearing_a_spot_in_lap_2_fails(self) -> None:
        names = failed([*LAP1, rep(1, "won", 2, True)])
        self.assertIn("lap 2: one head-first win did not clear a spot (2 in a row)", names)
        self.assertIn("lap 2: a miss after a head-first win started the spot's run again", names)
        self.assertEqual([n for n in failed([*LAP1, rep(1, "won", 2, True), rep(1, "won", 2, True)]) if "lap 2:" in n],
                         ["lap 2: a miss after a head-first win started the spot's run again"])

    def test_an_away_rep_in_a_run_neither_counts_nor_breaks_it(self) -> None:
        away = rep(1, "timeout_afk", 2, hp=1, armor=0)
        self.assertEqual(failed([*LAP1, MOVED, rep(1, "won", 2, True, **V), rep(1, "no_followup", 2, **V, **SWAP, **FOLLOW), away, SPAM,
                                 *HINTED, away, EXPOSED, rep(1, "won", 2, True), STAYED, *[rep(1, "won", 2, True, **V)] * 2]), [])  # nor breaks 2 losses in a row


class SprayTest(unittest.TestCase):
    def test_a_no_hit_spray_ends_the_rep_by_its_distance(self) -> None:
        name = "a no-hit spray ended its rep as spray_miss: 5 bullets past 900 u, 8 closer, not counted"
        far = SPRAY | {"shots": 5, "dist": 1200.0}
        self.assertEqual(failed([*LAP1[:3], far, *LAP1[4:], *LAP2]), [])
        self.assertEqual(failed([*LAP1[:3], far | {"shots": 8}, *LAP1[4:], *LAP2]), [name])  # past 900 u: 5
        self.assertEqual(failed([*LAP1[:3], SPRAY | {"shots": 5}, *LAP1[4:], *LAP2]), [name])  # within: 8
        self.assertEqual(failed([*LAP1[:3], SPRAY | {"my_hits": 1}, *LAP1[4:], *LAP2]), [name])
        self.assertEqual(failed([*LAP1[:3], rep(2, "lost"), *LAP1[4:], *LAP2]), [name])  # none

    def test_every_rep_with_a_shot_logs_the_distance(self) -> None:
        self.assertEqual(failed([*LAP1[:4], LAP1[4] | {"dist": None}, *LAP2]),
                         ["every rep with a shot logged his distance to the bot at his last shot"])
