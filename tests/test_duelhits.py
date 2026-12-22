"""His own hits and the gap to his next shot in a lost duel, his empty magazine (plan
reports/review-plan-2026-12-22.md, F4): coach.duelhits and its lines in coach.roundguide's hints."""
from __future__ import annotations

import unittest

from coach import duelhits as H, roundguide as R

DEATH = 10_000 + R.FLAG_LEAD
FLAG = {"tick": 10_000, "round": 3, "why": "untraded death next to team"}
HEAD = {"t": -0.375, "hitgroup": "head", "dmg": 95, "hp": 5}


def report(mine: list[float], his: list[float], **tr: object) -> dict:
    frames = [{"t": round(-1 + i / 16, 4), "me": [0, 0, 0, 0, 0], "killer": [1000, 0, 0, 180, 0]} for i in range(17)]
    trace = {"me": {"weapon": "AK-47", "health": 100}, "killer": {"weapon": "M4A4"}, "frames": frames,
             "my_shots": mine, "killer_shots": his} | tr
    return {"lost_duels": [{"tick": DEATH, "trace": trace}]}


def hint(g: dict, q: str) -> str:
    return next(x for x in g["questions"] if x["q"] == q)["hint"]


class LineTest(unittest.TestCase):
    def test_part(self) -> None:
        self.assertEqual([H.part(g) for g in ("head", "left_arm", "generic", "")], ["HEAD", "LEFT ARM", "him", "him"])

    def test_one_hit_and_the_next_shot(self) -> None:  # 411 r4
        f = {"shots": [-0.062, -0.375, -0.219], "hits": [HEAD]}
        self.assertEqual(H.line(f), ". You hit HEAD for 95, he had 5 HP left; your next shot came 0.16 s later")

    def test_more_hits_and_no_shot_after(self) -> None:  # D2a r12; Mirage r3 (the hurt 10 ticks after his one shot)
        f = {"shots": [-0.438, -0.344, -0.234, -0.141, -0.031], "ammo": 0,
             "hits": [{"t": -0.234, "hitgroup": "chest", "dmg": 25, "hp": 34}, {"t": -0.141, "hitgroup": "stomach", "dmg": 32, "hp": 2}]}
        self.assertEqual(H.line(f), ". You hit CHEST for 25, he had 34 HP left; your next shot came 0.09 s later;"
                                    " 2 hits in 5 shots left him on 2 HP; your magazine was empty")
        f = {"shots": [-0.25], "hits": [{"t": -0.094, "hitgroup": "right_arm", "dmg": 20, "hp": 80}]}
        self.assertEqual(H.line(f), ". You hit RIGHT ARM for 20, he had 80 HP left; you fired no shot after it")

    def test_nothing_hit(self) -> None:
        self.assertEqual(H.line({"shots": [-0.5], "hits": []}), ". You hit nothing in 1 shot")
        self.assertEqual(H.line({"shots": [-0.5] * 6, "hits": [], "ammo": 0}), ". You hit nothing in 6 shots; your magazine was empty")

    def test_never_fired_or_no_hits_read(self) -> None:
        self.assertEqual(H.line({"shots": [], "hits": [HEAD]}), "")
        self.assertEqual(H.line({"shots": [-0.5], "hits": None}), "")  # a report from before coach.duels read them

    def test_empty(self) -> None:
        self.assertTrue(H.empty({"weapon": "M4A1-S", "ammo": 0}))
        for me in ({"weapon": "M4A1-S", "ammo": 3}, {"weapon": "M4A1-S"}, {"ammo": 0}, {"weapon": "Smoke Grenade", "ammo": 0},
                   {"weapon": "Zeus x27", "ammo": 0}):
            self.assertFalse(H.empty(me), me)


class GuideTest(unittest.TestCase):
    def test_on_the_shot_first_hint(self) -> None:
        g = R.guide(report([-0.375, -0.219, -0.062], [-0.219], my_hits=[HEAD], my_ammo=10), FLAG)
        self.assertEqual(hint(g, "Who shot first?"), "Your burst began 0.38 s before you died, his 0.22 s: you fired first."
                                                     " You hit HEAD for 95, he had 5 HP left; your next shot came 0.16 s later")
        self.assertNotIn("You hit", hint(g, "Your first shot: were you standing still?"))
        g = R.guide(report([-0.5, -0.4], [-0.45], my_hits=[]), FLAG)
        self.assertTrue(hint(g, "Who shot first?").endswith("ms: a draw. You hit nothing in 2 shots"))

    def test_on_the_still_hint_when_he_never_fired(self) -> None:
        g = R.guide(report([-0.5], [], my_hits=[], my_ammo=0), FLAG)
        self.assertTrue(hint(g, "Your first shot: were you standing still?").endswith(
            "u/s. You hit nothing in 1 shot; your magazine was empty"))

    def test_never_fired_and_old_reports_unchanged(self) -> None:
        for args in (([], [-0.3]), ([-0.5], [-0.3])):  # no shot of his; a report without "my_hits"
            g = R.guide(report(*args), FLAG)
            self.assertFalse([q for q in g["questions"] if "You hit" in (q.get("hint") or "")])

    def test_trade_magazine(self) -> None:
        c = {"tick": DEATH, "dist": 206, "killer_dist": 600, "seen_s": 0.0, "me": {"weapon": "M4A1-S", "ammo": 0},
             "killer": {"weapon": "ak47"}}
        rep, flag = {"trade_chances": [c]}, {"kind": "trade", "round": 3, "death_tick": DEATH}
        self.assertTrue(hint(R._trade(rep, flag, DEATH), "What held you back?").endswith(
            "to the moment he was in sight; your magazine was empty"))
        c["me"]["ammo"] = 4
        self.assertTrue(hint(R._trade(rep, flag, DEATH), "What held you back?").endswith("to the moment he was in sight"))


if __name__ == "__main__":
    unittest.main()
