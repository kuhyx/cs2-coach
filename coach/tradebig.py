"""Trade drill: one big sentence on the HUD (plugins/TradeDrill/TradeDrill.Big.cs, DrillCore Sentence.cs).

Review 1797711430 (idea 1797711430-3): the text was barely visible, the HUD held 4 small lines and he lost reps
reading it. The plugin shows one short sentence at a time in big text under the crosshair: "TRADE!" at the cue, "Walk
to the green ring", then the result's first line; the lap, band, time left and "in a row" lines, the cue's note and
the result's other lines go to his console. Every rep row logs "hud_cue" (what the cue put on the screen: the word
alone, one line) and "hud_lines" (the most lines the HUD showed since the last rep: exactly 1).
"""
from __future__ import annotations

from coach import tradeaim

CUE = "TRADE!"
CHECK = "the HUD held one sentence at a time (hud_lines 1) and the cue put TRADE! alone on it"


def one_sentence(r: dict) -> bool:
    """A rep row of a plugin with the one-sentence HUD: one line at most, the cue's the word alone."""
    return r.get("hud_lines") == 1 and r.get("hud_cue") == CUE


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    return [(CHECK, bool(reps) and all(one_sentence(r) for r in reps)), *tradeaim.checks(reps)]
