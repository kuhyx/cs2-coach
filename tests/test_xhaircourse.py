"""coach.xhaircourse: the Workshop prefire courses scored from CS2's log (his run of 2026-12-14 is the format)."""
from __future__ import annotations

import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from coach import drillplan, gamelog, gui_data
from coach import xhaircourse as XC

T0 = float(int(time.time()) - 3600)
WINS = [(T0, T0 + 3000)]
ME = '"kuhy<0><[U:1:1]><TERRORIST>"'
STAGES = {1: "A-SITE", 2: "MID", 3: "B-APS", 4: "B-SITE"}


def stamp(t: float) -> str:
    return time.strftime("L %m/%d/%Y - %H:%M:%S: ", time.localtime(t))


def say(t: float, text: str) -> str:
    return f'{stamp(t)}{ME} say "{text}"'


def bot(n: int) -> str:
    return f'"W MELON {n}<{n}><BOT><CT>"'


def hit(t: float, n: int, group: str = "head") -> str:
    return (f'{stamp(t)}{ME} [0 0 0] attacked {bot(n)} [1 0 0] with "ak47" (damage "99") (damage_armor "0") '
            f'(health "1") (armor "0") (hitgroup "{group}")')


def kill(t: float, n: int, headshot: bool = True) -> str:
    return f'{stamp(t)}{ME} [0 0 0] killed {bot(n)} [1 0 0] with "ak47"' + (" (headshot)" if headshot else "")


def shot(t: float) -> str:
    """A bot hitting him: the run's bots shoot (coach.xhairfire)."""
    return f'{stamp(t)}{bot(1)} [1 0 0] attacked {ME} [0 0 0] with "m4a1" (hitgroup "chest")'


def stage(t: float, n: int, low: int = 0, deaths: int = 0, fire: bool = True) -> list[str]:
    """Stage `n` finished, from `t` on: the first hit of its first `low` bots is on the body."""
    out = [shot(t)] if fire else []
    for b in range(XC.BOTS):
        out += [hit(t + b, b, "chest")] if b < low else []
        out += [hit(t + b, b), kill(t + b, b)]
    end = t + XC.BOTS
    return [*out, say(end, f"{n}: {STAGES[n]} Complete"), say(end, "Time: 01:02:37"), say(end, f"Deaths: {deaths}")]


def logfile(lines: list[str]) -> Path:
    p = Path(tempfile.mkdtemp()) / "L1.log"
    p.write_text("\n".join(lines) + "\n")
    return p


class CourseTest(unittest.TestCase):
    def score(self, *parts: list[str], wins: list[tuple[float, float]] = WINS) -> dict:
        return XC.score([logfile([ln for p in parts for ln in p])], wins)

    def test_a_run_stage_by_stage(self) -> None:
        r = self.score([say(T0, "Welcome to the Mirage Prefire Course")], stage(T0 + 10, 1), stage(T0 + 100, 2, low=1),
                       stage(T0 + 200, 3, low=2), stage(T0 + 300, 4, deaths=1),
                       [say(T0 + 320, "Total accuracy: 70.5%"), say(T0 + 320, "Total deaths: 1")])
        self.assertEqual((r["clean_stages"], r["kills"], r["runs"], r["head_first_pct"]), (2, 48, 1, 93.8))
        self.assertEqual([(s["n"], s["stage"], s["head_first"], s["deaths"], s["clean"]) for s in r["stages"]],
                         [(1, "A-SITE", 12, 0, True), (2, "MID", 11, 0, True), (3, "B-APS", 10, 0, False),
                          (4, "B-SITE", 12, 1, False)])
        self.assertEqual(r["stages"][0]["secs"], 62.37)

    def test_the_best_run_counts(self) -> None:
        r = self.score(stage(T0, 1, low=5), stage(T0 + 100, 2), stage(T0 + 200, 1), stage(T0 + 300, 2), stage(T0 + 400, 3))
        self.assertEqual((r["runs"], r["clean_stages"]), (2, 3))
        same = self.score(stage(T0, 1), stage(T0 + 100, 1))  # one stage over and over is no run of three
        self.assertEqual((same["runs"], same["clean_stages"]), (2, 1))

    def test_a_restarted_stage_counts_its_last_bots(self) -> None:
        dead = [ln for b in range(6) for ln in (hit(T0 + b, b, "chest"), kill(T0 + b, b, headshot=False))]
        r = self.score(dead, [say(T0 + 7, "Died on 1: A-SITE with 6 bots left in 1 attempt.")], stage(T0 + 20, 1))
        self.assertEqual((r["kills"], r["stages"][0]["head_first"]), (18, 12))

    def test_nothing_finished_yet(self) -> None:
        r = self.score([hit(T0, 1), kill(T0, 1), kill(T0 + 1, 2)])  # the second: a kill with its hit line missing
        self.assertEqual((r["clean_stages"], r["kills"], r["stages"], r["head_first_pct"]), (0, 2, [], 100.0))  # over all kills
        self.assertIsNone(self.score([])["clean_stages"])

    def test_outside_the_drill_or_not_his_does_not_count(self) -> None:
        shot = f'{stamp(T0)}{bot(1)} [0 0 0] killed {ME} [1 0 0] with "ak47"'
        r = self.score(["no log line", shot, say(T0, "Time: 00:10:00"), say(T0, "Deaths: 3")], stage(T0 + 100, 1),
                       wins=[(T0 - 5, T0 + 5)])
        self.assertEqual((r["clean_stages"], r["kills"], r["stages"]), (None, 0, []))


class PlanTest(unittest.TestCase):
    def test_the_drill_is_the_course_and_scores_from_it(self) -> None:
        d = next(d for d in drillplan.read(gui_data.DRILLS)["drills"] if d["id"] == "xhair")
        self.assertEqual([w["id"] for w in d["launch"]["workshop"]], [3267302800, 3295650711, 3289507717])
        self.assertEqual((d["launch"].get("server"), d["launch"]["exec"], d["score"]), (None, "prefire", "log"))
        with mock.patch.object(gamelog, "log_files", lambda since: [logfile(stage(T0, 1) + stage(T0 + 100, 2))]):
            r = gamelog.score(d["metric"], WINS, T0, None, [])
        self.assertEqual((r.score, r.detail["runs"]), (2, 1))
