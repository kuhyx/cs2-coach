"""coach.strafeflow: the A-D flow drill's session, score, self-test, registration and plan entry."""
from __future__ import annotations

import unittest
import unittest.mock
from pathlib import Path

from coach import drillplan, gui_data, serverdrills
from coach import strafeflow as F


def stop(result: str, streak: int, ms: int | None = 90, t: float = 100.0, shots: int = 0) -> dict:
    return {"t": t, "result": result, "clean": result == "clean", "stop_ms": ms, "streak": streak,
            "shots": shots, "dry": True, "cue_speed": 215}


class SessionTest(unittest.TestCase):
    def test_any_map_and_the_rifles_speeds(self) -> None:
        self.assertEqual(F.maps(["de_mirage", "de_dust2"]), ["de_mirage", "de_dust2"])
        with unittest.mock.patch.object(F, "past_rows", return_value=[]):
            s = F.session("de_dust2")
            self.assertEqual(F.session("de_dust2", stops=12)["stops"], 12)
        self.assertEqual((s["weapon"], s["top"], s["stops"]), ("weapon_ak47", 215, F.SESSION_STOPS))
        self.assertEqual((s["level"], s["bests"], s["up"], s["pace"]), (0, [0, 0, 0], 20, "self"))
        self.assertNotIn("self_after", s)
        self.assertEqual(F.SESSION_STOPS, 40)
        self.assertLess(s["limit"], s["top"] / 2)


class ScoreTest(unittest.TestCase):
    def test_clean_pct_best_streak_and_median_stop(self) -> None:
        rs = [stop("clean", 1), stop("clean", 2), stop("slow", 0, 240), stop("clean", 1), stop("late", 0, None),
              {"t": 200.0, "event": "complete", "stops": 5}]
        g = F.score(rs)
        self.assertEqual((g["stops"], g["clean"], g["clean_pct"], g["best_streak"]), (5, 3, 60.0, 2))
        self.assertEqual(g["results"], {"clean": 3, "slow": 1, "late": 1})
        self.assertEqual(g["stop_ms"], 90)
        self.assertEqual((g["complete"], g["ended"], g["ended_t"]), (True, "complete", 200.0))
        self.assertEqual(g["shots"], 0)

    def test_attack_presses_are_shots_not_stops(self) -> None:
        shot = {"t": 101.0, "event": "shot", "shot": 1, "phase": "rest", "weapon": "weapon_ak47", "ammo": 0}
        g = F.score([stop("clean", 1), shot, stop("clean", 2, shots=1), {**shot, "t": 900.0, "shot": 2}],
                    [(90.0, 110.0)])
        self.assertEqual((g["stops"], g["shots"], g["best_streak"]), (2, 1, 2))

    def test_few_stops_and_no_end_give_no_pct_yet(self) -> None:
        g = F.score([stop("clean", 1)])
        self.assertEqual((g["clean_pct"], g["best_streak"], g["complete"]), (None, 1, False))
        self.assertEqual(F.score([])["clean_pct"], None)

    def test_only_stops_inside_his_windows(self) -> None:
        rs = [stop("clean", 1, t=100.0), stop("slow", 0, t=500.0), {"t": 110.0, "event": "timeup"}]
        self.assertEqual(F.score(rs, [(90.0, 105.0)])["stops"], 1)


class GateTest(unittest.TestCase):
    """By stops, not minutes (review 1797520644): 40 synced stops, then it counts."""

    def test_fewer_than_40_synced_stops_never_count(self) -> None:
        rs = [stop("clean", i + 1, t=100.0 + i) for i in range(39)]
        self.assertEqual(F.gate(F.score(rs)), "39 of 40 stops in sync")
        self.assertEqual(F.gate(F.score(rs + [{"t": 400.0, "event": "timeup", "stops": 39}])), "39 of 40 stops in sync")
        self.assertIsNone(F.gate(F.score(rs + [stop("slow", 0, 240, t=150.0)])))

    def test_a_complete_session_counts_and_its_pct_only_over_40(self) -> None:
        self.assertIsNone(F.gate(F.score([stop("clean", 1), {"t": 200.0, "event": "complete", "stops": 1}])))
        rs = [stop("clean", i + 1, t=100.0 + i) for i in range(F.MIN_STOPS - 1)]
        self.assertIsNone(F.score(rs)["clean_pct"])
        self.assertEqual(F.score(rs + [stop("slow", 0, 240, t=150.0)])["clean_pct"], 97.5)

    def test_the_coach_does_not_verify_a_short_session(self) -> None:
        ev = {"active_min": 5, "inputs": True, "seen_map": True, "ok_time": True, "ok_shots": True,
              "verified": True, "shots": 0, "need_shots": 0}
        rows = [stop("clean", 1), stop("clean", 2), {"t": 400.0, "event": "timeup", "stops": 2}]
        with unittest.mock.patch.object(serverdrills, "rows", return_value=rows):
            serverdrills.evidence("flow", ev, "s1", [(0.0, 1000.0)], "clean_pct")
        self.assertEqual((ev["verified"], ev["ok_reps"], ev["why"]), (False, False, "2 of 40 stops in sync"))


MISS = {"t": 99.0, "result": "no_move", "dir": "D", "peak": 0, "missed": 1, "after": 0, "level": 0, "clean": False}


OFF = {"t": 101.0, "result": "wrong_weapon", "weapon": "weapon_knife", "phase": "move", "dir": "A", "off": 1, "after": 3,
       "level": 1, "clean": False}


TURNED = {"t": 103.0, "event": "turned", "yaw_off": 20, "after": 7, "turns": 1, "level": 2}


def played() -> list[dict]:
    """The self-test's 12 stops as the plugin plays them: its first cue missed (MISS), then run;
    fast after stop 2, a cue off the AK after stop 3 (OFF), chain after stop 5."""
    out, streak, best = [MISS], 0, {0: 0, 1: 0, 2: 0}
    for i in range(12):
        lv = 0 if i < 2 else 1 if i < 5 else 2
        if i in (2, 5):
            streak = 0
        res = "let_go" if i % 3 == 2 else "clean"
        streak = streak + 1 if res == "clean" else 0
        best[lv] = max(best[lv], streak)
        out.append({**stop(res, streak, 480 if res == "let_go" else 266, shots=int(i >= 2)), "level": lv, "dir": "DA"[i % 2],
                    "level_best": best[lv], "gap_ms": None if i == 0 else 16 if lv == 2 else 716, "sounds": 2,
                    "react_ms": 250, "decel_ms": 16 if res == "clean" else 230, "counter": res == "clean", "keys": True,
                    "stop": i + 1, "weapon": "weapon_ak47", "yaw_off": 20 if 7 <= i < 10 else 0, "turns": int(i >= 7),
                    "cue_big": "STOP #ff0000", "in_sync": True, "synced": i + 1, "hud_lines": 1,
                    "hud_color": "#00ff00" if res == "clean" else "#ff0000", "hud_lead": [215.0, 6.45]})
        if i == 2:  # its knife on the next cue: not judged (coach.strafeflowweapon)
            out.append(OFF)
        if i == 6:  # it turns off the axis (coach.strafeflowaxis)
            out.append(TURNED)
    return named(out[:-1] + own() + out[-1:])  # its self-paced stops come after them; the cue ones last here, for good[-1]


def named(rs: list[dict]) -> list[dict]:
    """Each self row's side to start the next session on, as the plugin says it (coach.strafeflowside)."""
    from coach import strafeflowside as S
    out = []
    for i, r in enumerate(rs):
        g = F.score(rs[:i + 1] + [{"event": "complete"}]) if r.get("pace") == "self" else None
        out.append(r | ({"lead_next": S.lead_side(g), "lead_said": S.said(g)} if g else {}))
    return out


DING = ("UI.ArmsRace.Weapon_LevelDown", "UI.ArmsRace.Kill1")  # the self stop's sound: miss, clean
GAPS = {"clean": 0, "let_go": None, "late_tap": 47}  # the bot's key gaps: one tick, no tap, its 3 ticks of slowing


def own(streak: int = 0) -> list[dict]:
    """The self-test's self-paced stops: clean, (a short run), let_go, let_go (the prompt), clean (prompted,
    in sync: it ends), clean, late_tap x 3 (the roll), clean (prompted, a roll: it ends), clean."""
    out = []
    for i, res in enumerate(("clean", "let_go", "let_go", "clean", "clean", "late_tap", "late_tap", "late_tap", "clean", "clean")):
        on = i in (3, 8)
        streak = streak + 1 if res == "clean" else 0
        out.append({**stop(res, streak, 16 if res == "clean" else 230), "pace": "self", "short": int(i > 0), "blocked": int(i > 8), "peak": 215,
                    "cue_speed": 215, "sounds": 1, "sound": DING[res == "clean"], "gap_ms": GAPS[res], "release_ms": None if res == "late_tap" else 230 if res == "let_go" else 16,
                    "tap_v": 129 if res == "late_tap" else None, "under_ms": 76 if res == "late_tap" else None,
                    "react_ms": None, "keys": True, "weapon": "weapon_ak47",
                    "level": 0, "stop": 13 + i, "yaw_off": 0, "turns": 1, "cue_big": None, "dir": "DADADADADA"[i],
                    "switched": i > 0, "wrong_side": int(i > 0), "now_big": "NOW A" if i == 1 else None,
                    "lead": i == 0, "lead_skipped": 1, "in_sync": True, "synced": 13 + i, "prompted": on,
                    "prompt_kind": {3: "let_go", 8: "late"}.get(i), "tap_key": {3: "D", 8: "A"}.get(i),
                    "prompt_big": {3: "TAP D #ffa500", 8: "A DOWN, THEN LIFT D #ffa500"}.get(i),
                    "prompt_rest": {3: "TAP D #ffa500", 8: "A DOWN, THEN LIFT D #ffa500"}.get(i)})
    return aimed(out)


def aimed(own: list[dict]) -> list[dict]:
    """Its gap target from 47: hits, let-go misses, 5 hits in a row (stops 3 to 7), then 32 and no mark."""
    from coach import strafeflowbig as B, strafeflowtarget as T
    steps = T.ladder(T.TEST_TARGET, own)
    out = []
    for r, t in zip(own, steps):
        h = T.hit({**r, "gap_target": t})
        mark = "" if r["gap_ms"] is None or t == T.FLOOR_MS else f" {'✓' if h else '✗'}{t}"
        out.append({**r, "gap_target": t, "gap_hit": h, "said": B.words(r) + mark, "hud_lines": 1, "hud_color": B.color(r)})
    return out


class SelfTestTest(unittest.TestCase):
    def test_stage_and_checks(self) -> None:
        self.assertEqual(F.test_stage(Path("/nonexistent"), 2),
                         {"stops": F.TEST_STOPS + 10, "level": 0, "bests": [0, 0, 0], "up": 2, "pace": "cue",
                          "self_after": F.TEST_STOPS, "test_skip": F.TEST_SKIP, "lead": "D", "lead_stops": F.TEST_STOPS + 1, "gap_target": 47})
        good = played()
        self.assertTrue(all(ok for _, ok in F.test_checks(good)), F.test_checks(good))
        armed = [*good[:-1], {**good[-1], "dry": False, "shots": 0}]
        self.assertEqual([name for name, ok in F.test_checks(armed) if not ok],
                         ["nothing to shoot at any stop: rifle empty, no knife"])
        unarmed = [{**r, "shots": 0} for r in good]
        self.assertEqual([name for name, ok in F.test_checks(unarmed) if not ok], ["an attack press was counted as a shot"])
        bad = [{**stop("stuck", 0, None), "dry": False}]
        self.assertEqual([name for name, ok in F.test_checks(bad) if ok], ["STOP came only once he was at speed (no early stop)"])
        self.assertFalse(any(ok for _, ok in F.test_checks([])))


class RegisteredTest(unittest.TestCase):
    def test_server_drill_and_daily_warmup_before_strafe(self) -> None:
        sd = serverdrills.get("flow")
        assert sd is not None and sd.selftest is not None
        self.assertEqual((sd.plugin, sd.client_cfg, sd.selftest.map), ("StrafeFlow", None, "de_dust2"))
        self.assertEqual((sd.maps, sd.session, sd.score, sd.gate), (F.maps, F.session, F.score, F.gate))
        plan = [d for d in drillplan.read(gui_data.DRILLS)["drills"] if not d.get("off")]
        ids = [d["id"] for d in plan]
        self.assertEqual(ids.index("flow") + 1, ids.index("strafe"))
        flow = plan[ids.index("flow")]
        self.assertEqual((flow["minutes"], flow["daily"], flow["warmup"], flow["metric"], flow["min_shots"]),
                         (5, True, True, "tap_pct", 0))
