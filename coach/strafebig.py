"""Strafe drill: one big sentence on the HUD (plugins/StrafeDrill/StrafeDrill.Big.cs, DrillCore Sentence.cs).

kuhy, 2026-12-20: "there should be at most one sentence at all times in ALL DRILLS EVERYWHERE, and the font size
should be MUCH BIGGER, see how trade your mate managed that" (idea 1797711430-3, the trade drill's OneSentence and
BigHud). The plugin's HUD held the task with the time left and the last result under it, in small center text; it
now shows one short sentence in big text under the crosshair: the block's task before he comes, nothing in the
fight, then the rep's result through the pause. The time left, the rates and the result's detail go to his console.
Every rep row logs "hud_result" (the result's sentence: one word, at most one number, one line) and "hud_lines" (the
most lines the HUD showed since the last rep: exactly 1), and the self-test fails otherwise.
"""
from __future__ import annotations

import re

WORDS = ("COUNTER", "FAST", "EARLY", "MOVING", "RELEASED", "LATE", "STILL", "PARKED", "NO SHOT", "BLOCKED")  # EARLY: coach.strafeearly; FAST: coach.strafelevel; LATE: coach.strafelate; BLOCKED: coach.strafeblocked
RESULT = re.compile(rf"(?:{'|'.join(WORDS)})(?: \+?\d+ (?:ms|u/s)| \d+/\d+)?|FINISH \d+|SPRAYED \d+")  # n/target: coach.strafegoal  # FINISH <bot hp>: coach.strafefollow; SPRAYED: coach.strafespray
CHECK = "the HUD held one sentence at a time (hud_lines 1) and each result was one word and one number"


def one_sentence(r: dict) -> bool:
    """A rep row of the plugin with the one-sentence HUD: one line at most, its result one word (and one number)."""
    return r.get("hud_lines") == 1 and isinstance(r.get("hud_result"), str) and RESULT.fullmatch(r["hud_result"]) is not None


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    return [(CHECK, bool(reps) and all(one_sentence(r) for r in reps))]
