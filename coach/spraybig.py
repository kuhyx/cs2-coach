"""Spray drill: one big sentence on the HUD (plugins/SprayDrill/SprayDrill.Big.cs, DrillCore Sentence.cs).

kuhy, 2026-12-20: "there should be at most one sentence at all times in ALL DRILLS EVERYWHERE, and the font size
should be MUCH BIGGER, see how trade your mate managed that" (the trade drill's idea 1797711430-3). The plugin shows
one short sentence at a time in big text under the crosshair: "Spray the whole magazine in one hold" while he plays,
then the result's first line ("First 10: 7/10 on him", "PERFECT: 30/30", "RELEASED at 14/30"); the spot, gun,
speed, median, time left, keys and per-10 advice go to his console. Every spray row logs "hud_said" (the result's
sentence: one line) and "hud_lines" (the most lines the HUD showed since the last spray: exactly 1).
"""
from __future__ import annotations

CHECK = "the HUD held one sentence at a time (hud_lines 1) and each result put one line on it"


def one_sentence(r: dict) -> bool:
    """A spray row of the one-sentence HUD: one line at most, the result's sentence one line."""
    said = r.get("hud_said")
    return r.get("hud_lines") == 1 and isinstance(said, str) and said != "" and "\n" not in said


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    sprays = [r for r in reps if "result" in r]
    return [(CHECK, bool(sprays) and all(one_sentence(r) for r in sprays))]
