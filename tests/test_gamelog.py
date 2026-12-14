"""Drill scores from CS2 server-log lines (format from libserver.so / libengine2.so)."""
from __future__ import annotations

import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from coach import gamelog as GL

ME = '"kuhy<2><[U:1:1]><CT>"'
BOT = '"Bot{n}<{u}><BOT><TERRORIST>"'


def stamp(t: float) -> str:
    return time.strftime("L %m/%d/%Y - %H:%M:%S: ", time.localtime(t))


def hit(t: float, group: str, n: int = 1, at: int = 100) -> str:
    return (stamp(t) + f'{ME} [0 0 0] attacked {BOT.format(n=n, u=10 + n)} [{at} 0 0] with "ak47" '
            f'(damage "3") (damage_armor "0") (health "97") (armor "0") (hitgroup "{group}")')


def kill(t: float, n: int = 1, hs: bool = True, at: int = 100) -> str:
    return stamp(t) + f'{ME} [0 0 0] killed {BOT.format(n=n, u=10 + n)} [{at} 0 0] with "ak47"' + (" (headshot)" if hs else "")


def nade(t: float, kind: str, x: float) -> str:
    return stamp(t) + f'{ME} threw {kind} [{x:.0f} 0 0]'


class GameLogTest(unittest.TestCase):
    def setUp(self) -> None:
        self.t0 = float(int(time.time()) - 3600)
        self.wins = [(self.t0, self.t0 + 3000)]

    def evs(self, lines: list[str]) -> list[GL.Ev]:
        p = Path(tempfile.mkdtemp()) / "L1.log"
        p.write_text("\n".join(lines) + "\n")
        evs, n = GL.events([p], self.wins)
        self.assertEqual(n, len(lines))
        return evs

    def test_parse_kinds(self) -> None:
        bot_hit = stamp(self.t0) + f'{BOT.format(n=1, u=11)} [0 0 0] attacked {ME} [0 0 0] with "ak47" (damage "3") (damage_armor "0") (health "97") (armor "0") (hitgroup "chest")'
        e = self.evs([hit(self.t0, "head"), kill(self.t0 + 1), nade(self.t0 + 2, "smokegrenade", 5), bot_hit,
                      stamp(self.t0 + 3) + 'World triggered "Round_Start"'])
        self.assertEqual([x.kind for x in e], ["hit", "hit", "kill", "nade", "round"])
        self.assertEqual((e[0].mine, e[0].hitgroup), (True, "head"))
        self.assertFalse(e[1].mine)  # the bot shooting me
        self.assertTrue(e[2].headshot)
        self.assertEqual(e[3].pos, (5.0, 0.0, 0.0))

    def test_clean_runs(self) -> None:
        clean = [x for i in range(5) for x in (hit(self.t0 + i, "head", i), kill(self.t0 + i, i))]
        low = [x for i in range(5) for x in (hit(self.t0 + 100 + i, "chest" if i == 2 else "head", i), kill(self.t0 + 100 + i, i))]
        r = GL.clean_runs(self.evs(clean + low))  # 95 s apart: two runs
        self.assertEqual((r["runs"], r["clean_runs"]), (2, 1))

    def test_spray_hits(self) -> None:
        lines, clicks = [], []
        for k in range(6):  # six 1.2 s sprays, 5 s apart; 7 torso hits + 2 legs each
            t = self.t0 + 10 + k * 5
            clicks += [(t + 0.2, "b+", "1"), (t + 1.4, "b-", "1")]
            lines += [hit(t + 0.5, "chest")] * 7 + [hit(t + 0.6, "left leg")] * 2
        r = GL.spray_hits(self.evs(lines), GL.sprays(clicks))
        self.assertEqual((r["sprays"], r["hits_of_10"]), (6, 7))

    def test_spray_with_a_kill_is_skipped_and_taps_ignored(self) -> None:
        clicks = [(self.t0 + 10.2, "b+", "1"), (self.t0 + 11.4, "b-", "1"), (self.t0 + 20, "b+", "1"), (self.t0 + 20.1, "b-", "1")]
        r = GL.spray_hits(self.evs([hit(self.t0 + 10.5, "chest"), kill(self.t0 + 10.6)]), GL.sprays(clicks))
        self.assertEqual((r["sprays"], r["hits_of_10"]), (0, None))

    def test_lineups_learn_then_land(self) -> None:
        # first session: miss, miss, land -> spot learned at x=1000; a single throw teaches nothing
        first = [nade(self.t0, "smokegrenade", 1400), nade(self.t0 + 20, "smokegrenade", 1200),
                 nade(self.t0 + 40, "smokegrenade", 1000), nade(self.t0 + 41, "smokegrenade", 1000),  # Z rethrow
                 nade(self.t0 + 60, "flashbang", 9000)]
        r = GL.landed(self.evs(first), "de_mirage", {})
        self.assertEqual((r["landed_of_5"], r["learned"]), (None, [{"nade": "smokegrenade", "pos": [1000.0, 0.0, 0.0]}]))
        book = {"de_mirage": r["learned"]}
        again = [nade(self.t0 + 100, "smokegrenade", 1030)]  # first throw within 90 units
        self.assertEqual(GL.landed(self.evs(again), "de_mirage", book)["landed_of_5"], 1)
        missed = [nade(self.t0 + 200, "smokegrenade", 1500), nade(self.t0 + 220, "smokegrenade", 1010)]
        self.assertEqual(GL.landed(self.evs(missed), "de_mirage", book)["landed_of_5"], 0)

    def test_save_lineups_dedupes(self) -> None:
        with mock.patch.object(GL, "LINEUPS", Path(tempfile.mkdtemp()) / "lineups.json"):
            GL.save_lineups("m", [{"nade": "smokegrenade", "pos": [0, 0, 0]}])
            GL.save_lineups("m", [{"nade": "smokegrenade", "pos": [10, 0, 0]}])
            self.assertEqual(len(GL.load_lineups()["m"]), 1)

    def test_head_first_per_peek(self) -> None:
        t = self.t0
        one_taps = [x for i in range(6) for x in (hit(t + i, "head"), kill(t + i))]
        chest_then_head = [x for i in range(4) for x in (hit(t + 10 + i, "chest"), hit(t + 10 + i, "head"), kill(t + 10 + i))]
        r = GL.head_first(self.evs(one_taps + chest_then_head))
        self.assertEqual((r["peeks"], r["head_first"], r["head_first_pct"]), (10, 6, 60.0))

    def test_head_first_needs_enough_peeks_and_counts_an_unfinished_one(self) -> None:
        r = GL.head_first(self.evs([hit(self.t0, "stomach"), hit(self.t0 + 1, "head"), kill(self.t0 + 1),
                                    hit(self.t0 + 2, "head")]))
        self.assertEqual((r["peeks"], r["head_first"], r["head_first_pct"]), (2, 1, None))

    def test_the_host_with_user_id_0_is_me(self) -> None:
        line = hit(self.t0, "head").replace("kuhy<2>", "kuhy<0>")
        self.assertTrue(self.evs([line])[0].mine)

    def test_head_first_a_moved_bot_is_a_new_peek(self) -> None:
        # armored bot: head hit, survives; F7 moves it; chest hit, then the kill
        r = GL.head_first(self.evs([hit(self.t0, "head"), hit(self.t0 + 2, "chest", at=900),
                                    hit(self.t0 + 2, "head", at=900), kill(self.t0 + 2, at=900)]))
        self.assertEqual((r["peeks"], r["head_first"]), (2, 1))

    def test_outside_the_session_is_ignored(self) -> None:
        p = Path(tempfile.mkdtemp()) / "L1.log"
        p.write_text(hit(self.t0 - 600, "head") + "\n")
        self.assertEqual(GL.events([p], self.wins), ([], 0))


if __name__ == "__main__":
    unittest.main()
