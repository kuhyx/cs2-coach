"""Crosshair drill: one big sentence on the HUD (plugins/XhairReplay/XhairReplay.Big.cs, DrillCore Sentence.cs).

kuhy, 2026-12-20: "there should be at most one sentence at all times in ALL DRILLS EVERYWHERE, and the font size
should be MUCH BIGGER, see how trade your mate managed that". Every rep row logs "hud_said" (the result's sentence)
and "hud_lines" (the most lines the HUD showed since the last rep's row: exactly 1).
"""
from __future__ import annotations

CHECK = "the HUD held one sentence at a time (hud_lines 1) and each result was one line"


def one_sentence(r: dict) -> bool:
    """A rep row of the one-sentence HUD: one line at most since the last one, its result one line."""
    said = r.get("hud_said")
    return r.get("hud_lines") == 1 and isinstance(said, str) and said != "" and "\n" not in said


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    rows = [r for r in reps if "result" in r]
    return [(CHECK, bool(rows) and all(one_sentence(r) for r in rows))]
