"""The lineups drill's one big sentence (reviews 1797862708 and 1797863474; plugins/NadeDrill/NadeDrill.Big.cs).

kuhy, 2026-12-20: "there should be at most one sentence at all times in ALL DRILLS EVERYWHERE, and the font size
should be MUCH BIGGER, see how trade your mate managed that". The HUD stacked the set's call, the spot, the view,
the score and clock, the suspect, bias and technique lines (about 7 at 11 s). The plugin now runs DrillCore's
BigHud + OneSentence: before a throw "Closet Molotov: left click" (a call only its call), a result "MISSED 292",
then its fix in its place; the rest goes to his console. Each throw row says "hud_lines", the most lines the HUD
showed since the row before, and "technique" (the line that left the HUD).
"""
from __future__ import annotations

FIELDS = ("hud_lines", "technique")  # the throw row's fields for it


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """`rows`: the self-test's throw rows. The HUD never held more than one line, and it held one."""
    lines = [r.get("hud_lines") for r in rows]
    return [(f"one sentence: the HUD never held more than one line (hud_lines {sorted(set(map(str, lines)))})",
             bool(rows) and all(n in (0, 1) for n in lines) and 1 in lines
             and all("technique" in r for r in rows))]
