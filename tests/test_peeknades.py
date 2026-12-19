"""coach.peeknades: the grenades he died holding go onto each peek spot's "me"."""
from __future__ import annotations

import unittest

from coach import peeknades, peekreplay
from tests.test_peekreplay import duel


class PeekNades(unittest.TestCase):
    def test_held_by_death_tick(self):
        m = {"flagged_rounds": [{"death_tick": 17603, "held": ["flashbang", "HE", "decoy"]},
                                {"death_tick": 900, "held": []}, {"held": ["smoke"]}]}
        self.assertEqual(peeknades.held(m), {17603: ["weapon_flashbang", "weapon_hegrenade"], 900: []})
        self.assertEqual(peeknades.held({}), {})

    def test_spot_gets_his_grenades(self):
        d = duel("Underpass", "Underpass", 3) | {"tick": 17603}
        m = {"map": "de_mirage", "lost_duels": [d, duel("A", "B", 4, traced=False)],
             "flagged_rounds": [{"death_tick": 17603, "held": ["molotov", "incendiary", "smoke"]}]}
        self.assertEqual(len(peeknades.traced(m)), 1)
        spot = peekreplay.spots([m])["de_mirage"][0]
        self.assertEqual(spot["me"]["nades"], ["weapon_molotov", "weapon_incgrenade", "weapon_smokegrenade"])
        unflagged = peekreplay.spots([m | {"flagged_rounds": []}])["de_mirage"][0]
        self.assertEqual(unflagged["me"]["nades"], [])
        self.assertEqual(peekreplay.replay_spot({"duel": d, "mine": "A", "theirs": "B", "count": 1})["me"]["nades"], [])


if __name__ == "__main__":
    unittest.main()
