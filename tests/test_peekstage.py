"""coach.peekstage: every peek enemy is at full HP, armor and helmet; the old ladder's rows in the score."""
from __future__ import annotations

from coach import peekreplay, peekstage
from coach.paths import ROOT

PLUGIN = ROOT / "plugins" / "PeekReplay"


def rep(stage: int, win: bool) -> dict:
    return {"spot": 1, "result": "won" if win else "lost", "won": win, "head_first": win or None, "stage": stage}


def test_no_easier_enemy_in_the_plugin() -> None:
    code = "\n".join(f.read_text() for f in PLUGIN.glob("*.cs"))
    assert "Game.Equip(bot, Game.Sturdy(s.Killer));" in code and "Game.Equip(o, Game.Sturdy(s.Killer));" in code
    assert "Helmet = false" not in code and "LowReactX" not in code and not (PLUGIN / "Stage.cs").exists()
    game = (ROOT / "plugins" / "DrillCore" / "Game.cs").read_text()
    assert "Health = 100, Armor = 100, Helmet = true" in game and "Health = 1, Armor = 0, Helmet = false" in game


def test_checks_fail_on_a_weaker_enemy() -> None:
    full = {"killer_armor": 100, "killer_helmet": True}
    assert dict(peekstage.checks([full]))[peekstage.FULL]
    for bad in ([], [full, full | {"killer_helmet": False}], [full | {"killer_armor": 93}], [full | {"stage": 0}], [{}]):
        assert not dict(peekstage.checks(bad))[peekstage.FULL]


def test_head_first_pct_leaves_out_the_old_easier_reps() -> None:
    new = {"spot": 3, "result": "won", "won": True, "head_first": True}
    out = peekreplay.score([rep(1, True), rep(1, False), rep(0, True), rep(0, True), new, {"event": "timeup"}])
    assert (out["reps"], out["head_first"], out["head_first_pct"]) == (5, 2, 66.7)
    assert (out["low_reps"], out["low_head_first"]) == (2, 2) and peekstage.stage({"stage": None}) == peekstage.TOP
