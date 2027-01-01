"""coach.xhairfire: only runs in which a bot hit him count for the course's gate."""
from __future__ import annotations

import unittest

from coach import xhaircourse as XC
from coach import xhairfire as XF
from tests.test_xhaircourse import ME, T0, WINS, bot, logfile, shot, stage, stamp


def run(t: float, fire: bool, low: int = 0) -> list[str]:
    return [ln for n in (1, 2, 3) for ln in stage(t + n * 50, n, low=low, fire=fire)]


class FireTest(unittest.TestCase):
    def score(self, *parts: list[str]) -> dict:
        return XC.score([logfile([ln for p in parts for ln in p])], WINS)

    def test_a_silent_run_does_not_count_and_the_bots_come_next(self) -> None:
        # as on 2026-12-14: the finished run silent, the shots only after it
        r = self.score(run(T0, fire=False), [shot(T0 + 180)])
        self.assertEqual((r["clean_stages"], r["next_mode"]), (0, "Medium"))
        self.assertEqual(r["run_list"], [{"bots_fire": False, "clean": 3, "stages": 3}])

    def test_the_best_run_with_shooting_bots_counts(self) -> None:
        r = self.score(run(T0, fire=False), stage(T0 + 300, 1), stage(T0 + 350, 2, low=2, fire=False))
        self.assertEqual((r["clean_stages"], [x["bots_fire"] for x in r["run_list"]]), (1, [False, True]))

    def test_silent_until_the_first_stage_is_head_first(self) -> None:
        self.assertEqual(self.score(run(T0, fire=False, low=2))["next_mode"], "Safe")

    def test_a_kill_on_him_is_enough_and_other_lines_are_not(self) -> None:
        killed = f'{stamp(T0)}{bot(2)} [1 0 0] killed {ME} [0 0 0] with "m4a1_silencer" (headshot)'
        fell = f'{stamp(T0)}{ME} [0 0 0] committed suicide with "world"'
        mine = f'{stamp(T0)}{ME} [0 0 0] killed {bot(2)} [1 0 0] with "ak47"'
        self.assertEqual(XF.shots_on_me([logfile([killed, fell, mine, "noise"])], WINS), [T0])
        self.assertEqual(XF.shots_on_me([logfile([killed])], [(T0 + 60, T0 + 90)]), [])


if __name__ == "__main__":
    unittest.main()
