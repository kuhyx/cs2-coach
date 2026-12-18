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
            {"label": "The set-up, 5 s before: where are you going, where is your team?", "cmd": "demo_gototick 10000"},
            {"label": "Paused just before he shoots: where is your crosshair?",
             "cmd": f"demo_gototick {DEATH - 48 - 32}; demo_pause"},
            {"label": "Your first shot, at quarter speed: were you still?",
             "cmd": f"demo_gototick {DEATH - 32 - 32}; demo_timescale 0.25"}])
        self.assertEqual(g["facts"], {"his_gun": "M4A4", "my_gun": "AK-47", "my_hp": 76, "nades": ["flashbang"],
                                      "gap_s": 0.25, "aim_off": 0.0, "speed": 0})
        self.assertEqual([(q["q"], q["answer"], q.get("why")) for q in g["questions"]], [
            ("Who shot first?", 1, "0.25 s apart"),
            ("When he started shooting, where was your crosshair?", 0, "0° off him"),
            ("Your first shot: were you standing still?", 0, "0 u/s, accurate below 73"),
            ("Could a teammate trade you?", None, None)])

    def test_first_shots(self) -> None:
        for mine, his, answer in [([-0.8], [-0.5], 0), ([-0.5], [-0.45], 2)]:
            with self.subTest(mine=mine):
                self.assertEqual(R.guide(report(mine, his), FLAG)["questions"][0]["answer"], answer)

    def test_moving_and_aim_off(self) -> None:
        # 10 u a frame = 160 u/s, over 0.34 * 215
        g = R.guide(report([-0.5], [-0.75], step=10, yaw=12), FLAG)
        self.assertEqual((g["facts"]["speed"], g["facts"]["aim_off"]), (160, 12.0))
        self.assertEqual([q["answer"] for q in g["questions"][1:3]], [1, 1])
        g = R.guide(report([-0.5], [-0.75], yaw=-170, gun="Galil-ish"), FLAG)  # unknown gun: 230 u/s
        self.assertEqual(g["questions"][1]["answer"], 2)
        self.assertEqual(g["questions"][2]["why"], "0 u/s, accurate below 78")

    def test_never_fired_opening(self) -> None:
        g = R.guide(report([], [-0.5]), FLAG | {"why": "lost opening duel"})
        self.assertEqual(len(g["jumps"]), 2)
        self.assertEqual([q["q"] for q in g["questions"]], [
            "When he started shooting, where was your crosshair?", "You never fired. Why?",
            "Did you have to take this duel first?"])
        self.assertNotIn("gap_s", g["facts"])

    def test_no_shots_seen(self) -> None:
        g = R.guide(report([], []), FLAG)
        self.assertEqual(len(g["jumps"]), 1)
        self.assertEqual([q["q"] for q in g["questions"]], ["Could a teammate trade you?"])

    def test_speed_one_frame(self) -> None:
        self.assertEqual(R.speed([{"t": 0, "me": [0, 0]}], 0), 0.0)


if __name__ == "__main__":
    unittest.main()
