"""coach.xhairlives: the prefire course by life and by bot spot, and the drill card's sentence about it."""
from __future__ import annotations

import time
import unittest
from unittest import mock

from coach import history, xhaircourse as XC, xhairlives as XL
from tests.test_xhaircourse import ME, T0, bot, logfile, stage, stamp

WINS = [(T0 - 5, T0 + 900)]
AT = "0 0 0"          # where he stands
FAR = "1600 0 100"    # a raised far spot
NEAR = "400 0 0"


def shot(t: float, n: int, at: str, group: str = "head", *, die: bool = True) -> list[str]:
    out = [f'{stamp(t)}{ME} [{AT}] attacked {bot(n)} [{at}] with "ak47" (hitgroup "{group}")']
    end = " (headshot)" if group == "head" else ""
    return out + ([f'{stamp(t)}{ME} [{AT}] killed {bot(n)} [{at}] with "ak47"{end}'] if die else [])


def died(t: float, n: int, at: str) -> str:
    return f'{stamp(t)}{bot(n)} [{at}] killed {ME} [{AT}] with "m4a1" (headshot)'


def session() -> list[str]:
    """Life 1: two kills, then the far bot he hit in the body gets him. Life 2: one kill, then the far bot again."""
    return [*shot(T0, 1, NEAR), *shot(T0 + 1, 2, "450 40 0"), *shot(T0 + 2, 3, FAR, "chest", die=False),
            *shot(T0 + 3, 3, FAR, "arm", die=False), died(T0 + 4, 3, "1660 0 100"),
            *shot(T0 + 10, 3, NEAR, "chest"), died(T0 + 11, 4, FAR), died(T0 + 20, 4, "1600 0 0")]


class ReadTest(unittest.TestCase):
    def test_lives_and_spots(self) -> None:
        d = XL.read([logfile(session())], WINS)
        self.assertEqual((d["lives"], d["best_life"], d["life_median"], d["head_first_pct"]), (3, 2, 1, 66.7))
        spots = {(s["away_m"], s["up_m"]): (s["kills"], s["deaths"], s["body_first"]) for s in d["spots"]}
        # 60 u apart is one spot; the same place 100 u lower is another
        self.assertEqual(spots, {(30, 2): (0, 2, 1), (30, 0): (0, 1, 0), (8, 0): (3, 0, 1)})
        self.assertEqual(d["spots"][0]["pos"], [1600, 0, 100])  # the worst first

    def test_a_new_round_and_a_suicide_end_a_life_and_parked_bots_are_no_spot(self) -> None:
        d = XL.read([logfile([
            *shot(T0, 1, NEAR), f'{stamp(T0 + 1)}World triggered "Round_Start"',
            f'{stamp(T0 + 2)}World triggered "Round_Start"', *shot(T0 + 3, 2, NEAR), *shot(T0 + 4, 3, NEAR),
            f'{stamp(T0 + 5)}{ME} [{AT}] committed suicide with "world"', *shot(T0 + 6, 5, "0 0 -16437", "chest"),
        ])], WINS)
        self.assertEqual((d["lives"], d["best_life"], d["life_median"]), (3, 2, 1))
        self.assertEqual([(s["kills"], s["deaths"]) for s in d["spots"]], [(3, 0)])

    def test_nothing_logged(self) -> None:
        d = XL.read([logfile(["no log line"])], WINS)
        self.assertEqual(d, {"lives": 0, "best_life": 0, "life_median": None, "head_first_pct": None, "spots": []})
        self.assertIsNone(XL.sentence(d, False))

    def test_his_death_forgets_the_first_hit_for_the_stage_too(self) -> None:
        low = [*shot(T0, 0, NEAR, "chest", die=False), died(T0 + 1, 0, NEAR)]
        r = XC.score([logfile(low + stage(T0 + 10, 1))], WINS)
        self.assertEqual((r["stages"][0]["head_first"], r["lives"], r["best_life"]), (12, 2, 12))


class SentenceTest(unittest.TestCase):
    def test_the_two_worst_spots_and_the_best_life_until_a_stage_is_clean(self) -> None:
        d = XL.read([logfile(session())], WINS)
        worst = "Your worst bots: 30 m away, 2 m up (0 kills, 2 deaths) and 30 m away (0 kills, 1 death)"
        self.assertEqual(XL.sentence(d, False), worst + "; best life 2 bots.")
        self.assertEqual(XL.sentence(d, True), worst + ".")

    def test_one_or_no_bad_spot(self) -> None:
        one = XL.read([logfile([died(T0, 1, NEAR)])], WINS)
        self.assertEqual(XL.sentence(one, False), "Your worst bot: 8 m away (0 kills, 1 death).")
        won = XL.read([logfile(shot(T0, 1, NEAR))], WINS)
        self.assertEqual(XL.sentence(won, False), "Best life 1 bot.")
        self.assertIsNone(XL.sentence(won, True))
        low = XL.read([logfile([died(T0, 1, "400 0 -100")])], WINS)
        self.assertEqual(XL.sentence(low, False), "Your worst bot: 8 m away, 2 m down (0 kills, 1 death).")


class CardTest(unittest.TestCase):
    def card(self, rows: list[dict], lines: list[str]) -> str:
        XL._session.cache_clear()
        p = {"drills": [{"id": "dm", "metric": "kd", "how": "Play."},
                        {"id": "xhair", "metric": "clean_stages", "how": "Walk the course."}]}
        with mock.patch.object(history, "load", return_value=rows), \
             mock.patch.object(XL.gamelog, "log_files", return_value=[logfile(lines)]):
            got = XL.how(p)["drills"]
        self.assertEqual(got[0]["how"], "Play.")
        return got[1]["how"]

    def row(self, wins: list | None, score: int = 0, drill: str = "xhair") -> dict:
        return {"drill": drill, "started": time.time(), "evidence": {"wins": wins, "score": score}}

    def test_about_his_last_session_with_a_log(self) -> None:
        played = self.row([list(WINS[0])])
        empty = self.row([[T0 + 5000, T0 + 6000]])  # nothing logged in it: the one before
        rows = [played, self.row(None), {"drill": "xhair", "evidence": None}, self.row([list(WINS[0])], drill="dm"), empty]
        self.assertIn("best life 2 bots", self.card(rows, session()))

    def test_no_best_life_once_a_stage_was_clean(self) -> None:
        self.assertNotIn("best life", self.card([self.row([list(WINS[0])], score=1)], session()))

    def test_unchanged_without_anything_to_say(self) -> None:
        self.assertEqual(self.card([], []), "Walk the course.")
        self.assertEqual(self.card([self.row([list(WINS[0])], score=1)], shot(T0, 1, NEAR)), "Walk the course.")


if __name__ == "__main__":
    unittest.main()
