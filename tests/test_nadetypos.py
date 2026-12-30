"""coach.nadetypos: cs2util's typos in lineup names, fixed in the book and in his older rows' labels."""
import json
import re
import unittest
from pathlib import Path

from coach import nadedrill, nadetypos

REPO = Path(__file__).resolve().parent.parent
CS = (REPO / "plugins/NadeDrill/Typos.cs").read_text()


class TyposTest(unittest.TestCase):
    def test_fix(self) -> None:
        self.assertEqual(nadetypos.fix("T Ramp Fash From T Ramp (stand still, left click)"),
                         "T Ramp Flash From T Ramp (stand still, left click)")
        self.assertEqual(nadetypos.fix("CT Ct Lane Smoke From Tt Spawn"), "CT Ct Lane Smoke From T Spawn")
        self.assertEqual(nadetypos.fix("Bench Moloto From B Apartments"), "Bench Molotov From B Apartments")   # no Molotovv
        self.assertEqual(nadetypos.fix("T Smoke from TSpawn"), "T Smoke from TSpawn")   # a place name (his habits)
        self.assertEqual(nadetypos.fix("Fashion Molotovs Bompa"), "Fashion Molotovs Bompa")   # whole words only
        self.assertEqual(nadetypos.fix("Window Smoke"), "Window Smoke")
        self.assertIsNone(nadetypos.fix(None))
        self.assertEqual(nadetypos.fix(3), 3)

    def test_relabelled_lineup_keeps_its_history(self) -> None:
        old, new = next(iter(nadetypos.RELABELLED.items()))
        self.assertEqual(nadetypos.fix(old), new)
        self.assertEqual(dict(re.findall(r'\["([^"]+\))"\] = "([^"]+)"', CS)), nadetypos.RELABELLED)
        e = next(e for e in json.loads((REPO / "drills/lineups/de_mirage-01.json").read_text())
                 if e["id"] == "mirage-smoke-ct-spawn-smoke-from-tetris")
        self.assertEqual(nadedrill.book_spot("de_mirage", e)["label"], new)

    def test_plugin_table_is_the_same(self) -> None:
        """Typos.cs (Bias.Row, Taught.Landed read old labels through it) has coach.nadetypos's table."""
        self.assertEqual(dict(re.findall(r'\["(\w+)"\] = "([\w ]+)"', CS)), nadetypos.TYPOS)
        self.assertIn("Typos.Fix(Str(\"label\"))", (REPO / "plugins/NadeDrill/Bias.cs").read_text())
        self.assertIn("Typos.Fix(", (REPO / "plugins/NadeDrill/Taught.cs").read_text())

    def test_book_has_none(self) -> None:
        """The book's names and callouts are fixed (its ids and sources keep cs2util's slugs)."""
        for f in sorted((REPO / "drills/lineups").glob("*.json")):
            for e in json.loads(f.read_text()):
                for k in ("name", "callout"):
                    self.assertEqual(nadetypos.fix(e[k]), e[k], f"{f.name}: {e[k]}")


if __name__ == "__main__":
    unittest.main()
