"""Utility drill: one big sentence on the HUD (plugins/UtilityDrill/UtilityDrill.Big.cs, DrillCore Sentence.cs).

kuhy, 2026-12-20: "there should be at most one sentence at all times in ALL DRILLS EVERYWHERE, and the font size
should be MUCH BIGGER, see how trade your mate managed that" (the trade drill's idea 1797711430-3). The plugin shows
one short sentence at a time in big text under the crosshair: the rep's start flash ("FIRST THROW COUNTS", "REPEAT:
blue ring, blue dot, same jump"), "BLIND 2 s: CT flash from Long A" while he lines it up, "In the air...", then the
result, one word and one number ("USEFUL 2.4 s", "WASTED 12 HP", "SELF-FLASHED 1.1 s", "NO BURST"). The spot, try,
lap, goal and time left, why a throw was wasted ("MOVING 143 u/s", "340 u short-left"), the self-flash advice, "bots
react" and the target's colours go to his console. Every throw row logs "hud_lines" (the most lines the HUD showed
since the last throw: exactly 1), "hud_result" (the result's sentence) and "hud_cue" (the start flash's sentence).
"""
from __future__ import annotations

import re

CHECK = "the HUD held one sentence at a time (hud_lines 1), each cue and result one short line"

RESULT = re.compile(r"(USEFUL|WASTED) \d+(\.\d)? (s|HP)|SELF-FLASHED \d+(\.\d)? s|NO BURST")
CUE = re.compile(r"REPEAT: blue ring, blue dot, (same jump|crouched|same run|still)|FIRST THROW COUNTS"
                 r"|AGAIN: green = your match|ONCE MORE: behind your match|LAP \d+")


def said(r: dict, key: str, pat: re.Pattern[str]) -> bool:
    return isinstance(r.get(key), str) and pat.fullmatch(r[key]) is not None


def one_sentence(r: dict) -> bool:
    """A throw row of the one-sentence HUD: one line at most since the last throw, its cue and result one short line."""
    return r.get("hud_lines") == 1 and said(r, "hud_result", RESULT) and said(r, "hud_cue", CUE)


def checks(throws: list[dict]) -> list[tuple[str, bool]]:
    return [(CHECK, bool(throws) and all(one_sentence(r) for r in throws))]
