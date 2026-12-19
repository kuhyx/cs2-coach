"""coach.roundguide: the stops, numbers and questions of a flagged round's review."""
from __future__ import annotations

import unittest

from coach import roundguide as R

DEATH = 10_000 + R.FLAG_LEAD


def frames(step: float = 0.0, yaw: float = 0.0) -> list[dict]:
    """Him walking +x by `step` u a frame (1/16 s), looking `yaw`; the killer 1000 u ahead (+x)."""
    return [{"t": round(-1 + i / 16, 4), "me": [i * step, 0, 0, yaw, 0], "killer": [1000, 0, 0, 180, 0]}
            for i in range(17)]


def report(mine: list[float], his: list[float], step: float = 0.0, yaw: float = 0.0, gun: str = "AK-47",
           **kw: object) -> dict:
    trace = {"me": {"weapon": gun, "health": 76}, "killer": {"weapon": "M4A4"},
             "frames": frames(step, yaw), "my_shots": mine, "killer_shots": his}
    return {"lost_duels": [{"tick": 1}, {"tick": DEATH, "trace": trace}],
            "throws": [{"round": 2, "nade": "flashbang", "tick": 9000}, {"round": 2, "nade": "smokegrenade", "tick": DEATH + 5},
                       {"round": 1, "nade": "molotov", "tick": 100}], **kw}


FLAG = {"tick": 10_000, "round": 3, "why": "untraded death next to team"}


class GuideTest(unittest.TestCase):
    def test_no_trace_no_guide(self) -> None:
        self.assertIsNone(R.guide({}, FLAG))
        self.assertIsNone(R.guide({"lost_duels": [{"tick": DEATH}]}, FLAG))
        self.assertIsNone(R.guide({"lost_duels": [{"tick": DEATH, "trace": {"frames": []}}]}, {}))

    def test_he_shot_first_still_on_him(self) -> None:
        g = R.guide(report([-0.5], [-0.75]), FLAG)
        self.assertEqual(g["jumps"], [
            {"label": "The set-up, 5 s before: where are you going, where is your team?", "cmd": "demo_gototick 10000",
             "t": -5},
            {"label": "Paused just before he shoots: where is your crosshair?",
             "cmd": f"demo_gototick {DEATH - 48 - 32}; demo_pause", "t": -1.25},
            {"label": "Your first shot, at quarter speed: were you still?",
             "cmd": f"demo_gototick {DEATH - 32 - 32}; demo_timescale 0.25", "t": -1.0}])
        self.assertEqual(g["facts"], {"his_gun": "M4A4", "my_gun": "AK-47", "my_hp": 76, "nades": ["flashbang"],
                                      "gap_s": 0.25, "aim_off": 0.0, "aim_u": 0.0, "aim_dist": 1000, "speed": 0})
        self.assertEqual([(q["q"], q["answer"], q.get("why"), q.get("jump")) for q in g["questions"]], [
            ("Should you have taken this fight?", None, "76 HP", 0),  # coach.fightcall: the call before the aim
            ("Who shot first?", 1, "250 ms apart", None),
            ("When he started shooting, where was your crosshair?", 0, "0 u at 1000 u, 0.0° off him", 1),
            ("Your first shot: were you standing still?", 0, "0 u/s, accurate below 73", 2),
            ("Could a teammate trade you?", None, "", 0)])
        self.assertEqual(g["questions"][1]["hint"], "Your burst began 0.50 s before you died, his 0.75 s: he fired first")
        self.assertIn("your AK-47 is accurate only below 73 u/s", g["questions"][3]["hint"])
        self.assertTrue(all("hint" in q for q in g["questions"]))
        self.assertIn("you fired first", R.guide(report([-0.8], [-0.5]), FLAG)["questions"][1]["hint"])
        draw = R.guide(report([-0.5], [-0.45]), FLAG)["questions"][1]
        self.assertEqual((draw["options"][2], draw["answer"], draw["why"]), ("A draw: within 0.1 s", 2, "50 ms apart"))
        self.assertEqual(draw["hint"], "You both opened fire 50 ms apart, under 100 ms: a draw")

    def test_first_shots(self) -> None:
        for mine, his, answer in [([-0.8], [-0.5], 0), ([-0.5], [-0.45], 2)]:
            with self.subTest(mine=mine):
                self.assertEqual(R.guide(report(mine, his), FLAG)["questions"][1]["answer"], answer)

    def test_moving_and_aim_off(self) -> None:
        # 10 u a frame = 160 u/s, over 0.34 * 215
        g = R.guide(report([-0.5], [-0.75], step=10, yaw=1), FLAG)  # 1° at 1000 u: 17 u off his head
        self.assertEqual((g["facts"]["speed"], g["facts"]["aim_off"]), (160, 1.0))
        self.assertEqual([q["answer"] for q in g["questions"][2:4]], [1, 1])
        g = R.guide(report([-0.5], [-0.75], yaw=-170, gun="Galil-ish"), FLAG)  # unknown gun: 230 u/s
        self.assertEqual(g["questions"][2]["answer"], 2)
        self.assertEqual(g["questions"][3]["why"], "0 u/s, accurate below 78")

    def test_never_fired_opening(self) -> None:
        g = R.guide(report([], [-0.5]), FLAG | {"why": "lost opening duel"})
        self.assertEqual(len(g["jumps"]), 2)
        self.assertEqual([q["q"] for q in g["questions"]], [
            "Should you have taken this fight?", "When he started shooting, where was your crosshair?", "You never fired. Why?",
            "Did you have to take this duel first?"])
        self.assertNotIn("gap_s", g["facts"])

    def test_no_shots_seen(self) -> None:
        g = R.guide(report([], []), FLAG)
        self.assertEqual(len(g["jumps"]), 1)
        self.assertEqual([q["q"] for q in g["questions"]], ["Should you have taken this fight?", "Could a teammate trade you?"])

    def test_speed_one_frame(self) -> None:
        self.assertEqual(R.speed([{"t": 0, "me": [0, 0]}], 0), 0.0)
        self.assertEqual((R.gun("weapon_ak47"), R.gun("usp_silencer"), R.gun("Zap"), R.gun(None)), ("AK-47", "USP-S", "Zap", "?"))

    def test_death_tick_and_no_trace_kind(self) -> None:
        flag = {"tick": 1, "death_tick": DEATH, "round": 3, "kind": "utility", "held": ["HE"], "mate_dist": 2000}
        self.assertEqual(len(R.guide(report([-0.5], [-0.75]), flag)["jumps"]), 3)  # its duel found by death_tick
        g = R.guide({}, flag)
        self.assertEqual([j["t"] for j in g["jumps"]], [-5, -1])
        self.assertEqual([q["q"] for q in g["questions"]], ["Which grenades did you still have when you died?",
                                                            "Which one could have won this fight?",
                                                            "Where was your nearest teammate?"])

    def test_missed_trade(self) -> None:
        c = {"tick": DEATH, "dist": 300, "killer_dist": 800, "seen_s": 1.5, "me": {"weapon": "AK-47", "pos": [0, 0, 0],
             "ang": [0, 10]}, "killer": {"weapon": "m4a1", "pos": [800, 0, 0]}}
        flag = {"tick": 10_000, "death_tick": DEATH, "round": 3, "kind": "trade"}
        self.assertIsNone(R.guide({"trade_chances": [c | {"tick": 5}]}, flag))
        g = R.guide({"trade_chances": [c], "throws": []}, flag)
        self.assertEqual([j["t"] for j in g["jumps"]], [-5, 0, 1.5])
        self.assertEqual((g["facts"]["his_gun"], g["facts"]["aim_off"], g["facts"]["aim_u"]), ("M4A4", 10.0, 138.9))
        self.assertEqual([(q["answer"], q["jump"] if "jump" in q else None) for q in g["questions"]],
                         [(0, 2), (2, 1), (None, None)])
        self.assertIn("in sight 1.5 s after", g["questions"][0]["why"])
        self.assertIn("His killer had a M4A4, you a AK-47", g["questions"][2]["hint"])
        self.assertNotIn("other enemy", g["questions"][0]["hint"])
        hint = R.guide({"trade_chances": [c | {"busy": 1}], "throws": []}, flag)["questions"][0]["hint"]
        self.assertIn("; 1 other enemy nearer you in sight too", hint)
        g = R.guide({"trade_chances": [c | {"seen_s": 0.0, "me": {}}]}, flag)
        self.assertEqual([j["t"] for j in g["jumps"]], [-5, 0])
        self.assertEqual((len(g["questions"]), g["questions"][0]["jump"]), (2, 1))
        self.assertIn("in sight at once", g["questions"][0]["why"])


if __name__ == "__main__":
    unittest.main()
