"""coach.gamelog: finding the server logs, odd lines, and the score entry point."""
from __future__ import annotations

import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from coach import gamelog as GL

ME = '"kuhy<2><[U:1:1]><CT>"'
BOT = '"Bot<11><BOT><TERRORIST>"'
T0 = float(int(time.time()) - 3600)
WINS = [(T0, T0 + 3000)]


def stamp(t: float) -> str:
    return time.strftime("L %m/%d/%Y - %H:%M:%S: ", time.localtime(t))


def hit(t: float, group: str, who: str = ME, victim: str = BOT) -> str:
    return (stamp(t) + f'{who} [0 0 0] attacked {victim} [100 0 0] with "ak47" '
            f'(damage "3") (damage_armor "0") (health "97") (armor "0") (hitgroup "{group}")')


def kill(t: float) -> str:
    return stamp(t) + f'{ME} [0 0 0] killed {BOT} [100 0 0] with "ak47" (headshot)'


def round_start(t: float) -> str:
    return stamp(t) + 'World triggered "Round_Start"'


def logfile(lines: list[str]) -> Path:
    p = Path(tempfile.mkdtemp()) / "L1.log"
    p.write_text("\n".join(lines) + "\n")
    return p


class LogFilesTest(unittest.TestCase):
    def test_no_cs2_no_logs(self) -> None:
        with mock.patch.object(GL, "cs2_dir", lambda: None):
            self.assertEqual(GL.log_files(0), [])

    def test_recent_logs_in_both_places(self) -> None:
        cs2 = Path(tempfile.mkdtemp())
        csgo = cs2 / "game" / "csgo"
        (csgo / "logs").mkdir(parents=True)
        (csgo / "custom" / "logs").mkdir(parents=True)
        new, deep, old = csgo / "logs" / "b.log", csgo / "custom" / "logs" / "a.log", csgo / "logs" / "old.log"
        for p in (new, deep, old):
            p.write_text("x\n")
        os.utime(old, (T0 - 9999, T0 - 9999))
        (csgo / "logs" / "gone.log").symlink_to(csgo / "nowhere")  # stat fails: skipped
        (csgo / "logs" / "notes.txt").write_text("x")
        with mock.patch.object(GL, "cs2_dir", lambda: cs2):
            self.assertEqual(GL.log_files(T0), sorted([new, deep]))


class ParseTest(unittest.TestCase):
    def test_lines_that_are_not_events(self) -> None:
        self.assertIsNone(GL.parse_line("garbage"))
        self.assertIsNone(GL.parse_line(stamp(T0) + 'server cvar "mp_freezetime" = "0"'))

    def test_a_clock_the_platform_cannot_convert(self) -> None:
        # time.mktime raises OverflowError for dates before 1970 on some platforms (Windows)
        fake = mock.Mock(mktime=mock.Mock(side_effect=OverflowError))
        with mock.patch.object(GL, "time", fake):
            self.assertIsNone(GL.parse_line(hit(T0, "head")))
        fake.mktime.side_effect = ValueError
        with mock.patch.object(GL, "time", fake):
            self.assertIsNone(GL.parse_line(hit(T0, "head")))

    def test_bot_rules(self) -> None:
        self.assertTrue(GL._is_bot(None, "3"))
        self.assertTrue(GL._is_bot("BOT", "3"))
        self.assertTrue(GL._is_bot("", "0"))
        self.assertFalse(GL._is_bot("[U:1:1]", "0"))
        self.assertFalse(GL._is_bot("STEAM_1", "4"))


class EventsTest(unittest.TestCase):
    def test_the_same_line_in_two_files_counts_once(self) -> None:
        lines = [hit(T0, "head"), hit(T0, "head")]  # in one file: two hits
        evs, n = GL.events([logfile(lines), logfile(lines)], WINS)
        self.assertEqual((len(evs), n), (2, 2))

    def test_unreadable_file_is_skipped(self) -> None:
        missing = Path(tempfile.mkdtemp()) / "missing.log"
        evs, n = GL.events([missing, logfile([hit(T0, "head")])], WINS)
        self.assertEqual((len(evs), n), (1, 1))

    def test_between_windows_counts_as_a_line_only(self) -> None:
        wins = [(T0, T0 + 10), (T0 + 100, T0 + 110)]
        evs, n = GL.events([logfile([hit(T0 + 50, "head"), hit(T0 + 105, "chest")])], wins)
        self.assertEqual(([e.hitgroup for e in evs], n), (["chest"], 2))


class ScoresTest(unittest.TestCase):
    def test_clean_runs_ignore_the_bots_shots_and_split_on_rounds(self) -> None:
        bot_shoots = hit(T0, "chest", who=BOT, victim=ME)
        lines = [bot_shoots, round_start(T0)]
        for i in range(5):
            lines += [hit(T0 + 1 + i, "head"), kill(T0 + 1 + i)]
        lines += [round_start(T0 + 10), hit(T0 + 11, "chest")]
        evs, _ = GL.events([logfile(lines)], WINS)
        self.assertEqual(GL.clean_runs(evs), {"runs": 1, "clean_runs": 1, "head_pct": 83.3})
        self.assertEqual(GL.clean_runs([]), {"runs": 0, "clean_runs": 0, "head_pct": None})

    def test_sprays_only_mouse1(self) -> None:
        holds = GL.sprays([(0.0, "b+", "2"), (0.0, "b+", "1"), (0.5, "k+", "1"), (1.0, "b-", "2"),
                           (1.2, "b-", "1"), (2.0, "b-", "1")])
        self.assertEqual(holds, [(0.0, 10)])

    def test_head_first_rounds_end_peeks_and_bots_hits_do_not_count(self) -> None:
        lines = [hit(T0, "head"), hit(T0 + 1, "chest", who=BOT, victim=ME), round_start(T0 + 2),
                 hit(T0 + 3, "chest")]
        evs, _ = GL.events([logfile(lines)], WINS)
        self.assertEqual(GL.head_first(evs), {"peeks": 2, "head_first": 1, "head_first_pct": None})


class ScoreEntryTest(unittest.TestCase):
    def score(self, metric: str, lines: list[str], **kw) -> GL.LogScore:
        with mock.patch.object(GL, "log_files", lambda since: [logfile(lines)]):
            return GL.score(metric, WINS, T0, kw.get("mapname"), kw.get("input_evs", []))

    def test_clean_runs(self) -> None:
        lines = [x for i in range(5) for x in (hit(T0 + i, "head"), kill(T0 + i))]
        r = self.score("clean_runs", lines)
        self.assertEqual((r.lines, r.score, r.detail["runs"]), (10, 1, 1))
        self.assertIsNone(self.score("clean_runs", [hit(T0, "head")]).score)  # no full run yet

    def test_hits_of_10(self) -> None:
        holds = [e for k in range(5) for e in ((T0 + 10 * k + 0.1, "b+", "1"), (T0 + 10 * k + 1.2, "b-", "1"))]
        lines = [hit(T0 + 10 * k + 0.5, "chest") for k in range(5) for _ in range(6)]
        for m in ("hits_first10", "hits_of_10"):  # the drill's metric since idea 1797521996-2, and the old one
            r = self.score(m, lines, input_evs=holds)
            self.assertEqual((r.score, r.detail["sprays"]), (6, 5))

    def test_landed_of_5(self) -> None:
        book = Path(tempfile.mkdtemp()) / "lineups.json"
        book.write_text(json.dumps({"de_mirage": [{"nade": "smokegrenade", "pos": [1000, 0, 0]}]}))
        throw = stamp(T0) + f"{ME} threw smokegrenade [1010 0 0]"
        with mock.patch.object(GL, "LINEUPS", book):
            r = self.score("landed_of_5", [throw], mapname="de_mirage")
            self.assertEqual((r.score, r.detail["lineups_tried"]), (1, 1))
            self.assertIsNone(self.score("landed_of_5", [throw]).score)  # no map: nothing known

    def test_head_first_pct(self) -> None:
        lines = [x for i in range(10) for x in (hit(T0 + i, "head" if i < 7 else "chest"), kill(T0 + i))]
        self.assertEqual(self.score("head_first_pct", lines).score, 70.0)

    def test_unknown_metric_has_no_score(self) -> None:
        r = self.score("self", [hit(T0, "head")])
        self.assertEqual((r.lines, r.detail, r.score), (1, {}, None))


class LineupBookTest(unittest.TestCase):
    def test_missing_or_broken_book_is_empty(self) -> None:
        d = Path(tempfile.mkdtemp())
        with mock.patch.object(GL, "LINEUPS", d / "missing.json"):
            self.assertEqual(GL.load_lineups(), {})
        (d / "bad.json").write_text("{nope")
        with mock.patch.object(GL, "LINEUPS", d / "bad.json"):
            self.assertEqual(GL.load_lineups(), {})


if __name__ == "__main__":
    unittest.main()
