"""coach.setups: lost duels -> spots -> peek cfg."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from coach import setups


def duel(mine: str, theirs: str, rnd: int, x: float = 1.0) -> dict:
    return {"round": rnd, "tick": rnd * 100, "weapon": "ak47", "headshot": True,
            "me": {"x": x, "y": 2.0, "z": -3.0, "yaw": 90.0, "pitch": 5.5, "place": mine},
            "enemy": {"x": 10.0, "y": 20.0, "z": -30.25, "yaw": -90.0, "pitch": 0.0, "place": theirs}}


MATCHES = [
    {"map": "de_mirage", "lost_duels": [duel("Ladder", "Middle", 1), duel("BombsiteA", "Palace", 2)]},
    {"map": "de_mirage", "lost_duels": [duel("Ladder", "Middle", 3, x=7.0)]},
    {"map": "de_dust2", "lost_duels": [duel("LongA", "LongDoors", 4)]},
    {"map": None, "lost_duels": [duel("A", "B", 1)]},
]


class SpotsTest(unittest.TestCase):
    def test_groups_most_deaths_first_newest_duel(self) -> None:
        s = setups.spots(MATCHES)
        self.assertEqual(sorted(s), ["de_dust2", "de_mirage"])
        top = s["de_mirage"][0]
        self.assertEqual((top["mine"], top["theirs"], top["count"]), ("Ladder", "Middle", 2))
        self.assertEqual(top["duel"]["me"]["x"], 7.0)  # the newer of the two
        self.assertEqual(s["de_mirage"][1]["mine"], "BombsiteA")

    def test_caps_spots_per_map(self) -> None:
        many = [{"map": "de_nuke", "lost_duels": [duel(f"P{i}", "Q", i) for i in range(30)]}]
        self.assertEqual(len(setups.spots(many)["de_nuke"]), setups.MAX_SPOTS)


class RenderTest(unittest.TestCase):
    def test_spot_line_places_bot_then_player(self) -> None:
        line = setups.spot_commands(setups.spots(MATCHES)["de_dust2"][0])
        cmds = [c.strip() for c in line.split(";")]
        self.assertEqual(cmds[:5], ["setpos 10.0 20.0 -30.2", "setang 89 0 0", "bot_place",
                                    "setpos 1.0 2.0 -3.0", "setang 5.5 90.0 0"])
        self.assertIn("LongA vs LongDoors (1x, ak47)", cmds[5])

    def test_cfg_cycles_spots_with_binds(self) -> None:
        cfg = setups.render("de_mirage", setups.spots(MATCHES)["de_mirage"])
        self.assertIn("alias cs2coach_peek_next cs2coach_peek2", cfg)  # spot 1 -> next is 2
        self.assertIn("alias cs2coach_peek_next cs2coach_peek1; alias cs2coach_peek_again cs2coach_peek2", cfg)
        self.assertIn('bind "F7" "cs2coach_peek_next"', cfg)
        self.assertIn("bot_stop 1", cfg)
        self.assertNotIn('""', cfg)

    def test_empty_map_says_so(self) -> None:
        cfg = setups.render("de_anubis", [])
        self.assertIn("no lost duels on de_anubis", cfg)
        self.assertNotIn("bind", cfg)

    def test_write_one_cfg_per_map(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            files = setups.write(MATCHES, Path(d))
            self.assertEqual(sorted(f.name for f in files),
                             ["cs2coach_peeks_de_dust2.cfg", "cs2coach_peeks_de_mirage.cfg"])


if __name__ == "__main__":
    unittest.main()
