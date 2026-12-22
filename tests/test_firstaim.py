"""He fired first: the crosshair is measured at his own first bullet (plan reports/review-plan-2026-12-22.md, F2:
D2a r12 and 411 r4 were measured at the killer's, 0.14 and 0.16 s later), coach.duelmath.facts and roundguide._duel."""
from __future__ import annotations

import unittest

from coach import duelmath as D, roundguide as R, roundout

DEATH = 10_000 + R.FLAG_LEAD
FLAG = {"tick": 10_000, "round": 3, "why": "untraded death next to team"}


def report(mine: list[float], his: list[float]) -> dict:
    """The killer 1000 u ahead; he looks 2° off him (35 u) until -0.6 s, then on his head."""
    frames = [{"t": (t := round(-1 + i / 16, 4)), "me": [0, 0, 0, 2 if t < -0.6 else 0, 0], "killer": [1000, 0, 0, 180, 0]}
              for i in range(17)]
    trace = {"me": {"weapon": "AK-47", "health": 100}, "killer": {"weapon": "M4A4"}, "frames": frames,
             "my_shots": mine, "killer_shots": his}
    return {"lost_duels": [{"tick": DEATH, "trace": trace}]}


def aim(g: dict) -> dict:
    return next(q for q in g["questions"] if "crosshair" in q["q"])


class FirstAimTest(unittest.TestCase):
    def test_he_fired_first_by_same(self) -> None:
        g = R.guide(report([-0.64], [-0.5]), FLAG)  # 0.14 s first, as D2a r12
        q = aim(g)
        self.assertEqual((q["q"], q["answer"], q["why"]), ("At your first shot, where was your crosshair?", 2,
                                                          "35 u at 1000 u, 2.0° off him"))
        self.assertTrue(q["hint"].startswith("At your first shot your crosshair was 35 u from his head, 1000 u away"))
        self.assertEqual(g["jumps"][q["jump"]], {"label": "Paused just before your first shot: where is your crosshair?",
                                                 "cmd": f"demo_gototick {DEATH - 73}; demo_pause", "t": -1.14})
        self.assertEqual((g["facts"]["aim_u"], g["facts"]["aim_off"]), (34.9, 2.0))
        f = D.facts(report([-0.64], [-0.5])["lost_duels"][0]["trace"])
        self.assertEqual((f["aim_at"], f["off"]), ("mine", 0.0))  # "off" stays the killer's (coach.deathkinds' flank)
        self.assertEqual(D.facts(report([-0.6], [-0.5])["lost_duels"][0]["trace"])["aim_at"], "mine")  # exactly SAME

    def test_else_the_killers_first_bullet(self) -> None:
        for mine, his in [([-0.59], [-0.5]), ([-0.4], [-0.55]), ([-1.6], [-0.5]), ([], [-0.5])]:
            with self.subTest(mine=mine):  # a draw, he shot first, another fight (ENGAGED), never fired
                g = R.guide(report(mine, his), FLAG)
                q = aim(g)
                self.assertEqual((q["q"], q["answer"]), ("When he started shooting, where was your crosshair?", 0))
                self.assertEqual(g["jumps"][q["jump"]]["label"], "Paused just before he shoots: where is your crosshair?")
                self.assertTrue(q["hint"].startswith("At his first bullet"))

    def test_grenade_out_drops_it(self) -> None:
        g = R.guide(report([-0.64], [-0.5]), FLAG | {"in_hand": "High Explosive Grenade"})
        self.assertFalse([q for q in g["questions"] if q["q"] in roundout.AIM_QS])
        self.assertNotIn("aim_u", g["facts"])

    def test_never_fired_killed_by_one_shot(self) -> None:
        hint = next(q for q in R.guide(report([], [0.0]), FLAG)["questions"] if q["q"] == "You never fired. Why?")["hint"]
        self.assertEqual(hint, "His last burst was one shot, the one that killed you, and you never shot back:"
                               " watch the stop before his shot")  # 411 r1 read "He opened fire -0.00 s before"
        hint = next(q for q in R.guide(report([], [-0.31]), FLAG)["questions"] if q["q"] == "You never fired. Why?")["hint"]
        self.assertTrue(hint.startswith("He opened fire 0.31 s before you died and you never shot back"))


if __name__ == "__main__":
    unittest.main()
