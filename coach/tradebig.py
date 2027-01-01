"""Trade drill: one big sentence on the HUD (plugins/TradeDrill/TradeDrill.Big.cs, DrillCore Sentence.cs).

Review 1797711430 (idea 1797711430-3): the text was barely visible, the HUD held 4 small lines and he lost reps
reading it. The plugin shows one short sentence at a time in big text under the crosshair: "TRADE!" at the cue, "Walk
to the green ring", then the result's first line; the lap, band, time left and "in a row" lines, the cue's note and
the result's other lines go to his console. Every rep row logs "hud_cue" (what the cue put on the screen: the word
alone, one line) and "hud_lines" (the most lines the HUD showed since the last rep: exactly 1).

Idea 1798831481-1: the word waited for the HUD's 0.5 s timer and was missing from 3 of 7 stills taken 0.3 s after the
cue, so DrillCore's Flash now draws at once (Hud.cs) and every rep row logs "hud_cue_ms", the cue to TRADE! on the
screen. Older rows lack it; only the self-test reads it.
"""
from __future__ import annotations

from coach import tradeaim

CUE = "TRADE!"
CHECK = "the HUD held one sentence at a time (hud_lines 1) and the cue put TRADE! alone on it"
CUE_MS = 50   # TRADE! on the screen sooner than this after the cue: its tick, not the HUD's next timer
TICK_CHECK = "TRADE! was on the screen under 50 ms after the cue in every rep (hud_cue_ms)"


def one_sentence(r: dict) -> bool:
    """A rep row of a plugin with the one-sentence HUD: one line at most, the cue's the word alone."""
    return r.get("hud_lines") == 1 and r.get("hud_cue") == CUE


def on_the_tick(r: dict) -> bool:
    """A rep row whose cue's word was on the screen at once (no number: it never got there, or an old plugin)."""
    ms = r.get("hud_cue_ms")
    return ms is not None and ms < CUE_MS


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    return [(CHECK, bool(reps) and all(one_sentence(r) for r in reps)),
            (TICK_CHECK, bool(reps) and all(on_the_tick(r) for r in reps)), *tradeaim.checks(reps)]
