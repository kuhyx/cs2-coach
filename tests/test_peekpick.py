"""coach.peektest.pick: the self-test's spots skip an AWP or Scout killer (its exposed rep is staged instead)."""
from __future__ import annotations

from coach import peektest


def at(label: str, gun: str, units: float) -> dict:
    return {"label": label, "me": {"weapon": "weapon_ak47"}, "killer": {"weapon": gun},
            "me_frames": [[0, 0, 0, 0]], "frames": [[0, units, 0, 0]]}


def test_a_sniper_killer_comes_after_every_other_rifle_duel() -> None:
    # e2e 2026-12-19: dust2's nearest, Bombsite B vs Hole (AWP), had every stopped win won_exposed, no lap 2
    spots = [at("awp", "weapon_awp", 100), at("scout", "weapon_ssg08", 150), at("ak far", "weapon_ak47", 1500),
             at("ak", "weapon_ak47", 600)]
    assert [s["label"] for s in peektest.pick(spots, 4)] == ["ak", "ak far", "awp", "scout"]
