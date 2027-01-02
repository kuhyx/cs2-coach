"""The peek drill's one big sentence (idea 1797867216-2; plugins/PeekReplay/PeekReplay.Big.cs, DrillCore Sentence.cs).

Review 1797867216: the HUD held three small lines at once (the spot with its last 3, the rules with the clock, the
idle shots), barely readable in the frame at 46.62 s. The plugin now runs DrillCore's BigHud + OneSentence, as the
trade drill: before the duel one short line ("Stop, head: 1/2", the spot's counted wins of the ones it needs; a
stop-check or swing rep: its instruction; a two-enemy spot, a swing one too: the side the killer is on against the
other man, "Killer LEFT: 0/2", "Two men: 0/2" under SAME_DEG, [1798832836-4], PeekReplay.Side.cs: both men hold the
killer's gun, so the gun named neither; such a rep logs "killer_side_deg" (+: LEFT) and "two_hud", the sentence before
it), nothing in the fight, then the result as one word and one number in its
place ("HEAD 2/2", "SLOW 0.51", or "LEFT 9°" when a slow win's pre-aim missed, "SLID 154", "HIGH 5.0°"). The headline and the rest of the result, the spot line, the
rules with the clock, the idle shots and "Spot cleared" go to his console. Every rep row logs "hud_result" (the
result's sentence) and "hud_lines" (the most lines the HUD showed since the last rep: exactly 1); a counted win reads
HEAD or KILL (one shot), nothing else does.
"""
from __future__ import annotations

import re

WORDS = ("HEAD", "KILL", "HIGH", "LOW", "EARLY", "SLID", "LEFT", "RIGHT", "MOVING", "SWING", "SCOPED", "SLOW", "LATE", "MOVED",
         "BURST", "SPAM", "ALIVE", "HELD", "STAYED", "WRONG", "AWAY", "STUCK", "OFF", "LOST", "SWAP", "OTHER", "BODY",
         "HINT", "STAGE", "TIME")  # PeekReplay.Big.cs BigWord
RESULT = re.compile(rf"({'|'.join(WORDS)}) (?:\d+/\d+|\d+(?:\.\d+)?°?)")
WON = ("HEAD", "KILL")
CHECK = "one sentence: the HUD held one line at a time (hud_lines 1), each result one word and one number"
SAME_DEG = 3.0  # PeekReplay.Side.cs SameDeg
SIDE = "a two-enemy rep's sentence named the killer's side by his logged bearing (unless a stop-check or aim one)"


def one_sentence(r: dict) -> bool:
    """A rep row: one HUD line at most, its result one word and one number, HEAD or KILL exactly when counted."""
    m = RESULT.fullmatch(r["hud_result"]) if isinstance(r.get("hud_result"), str) else None
    return r.get("hud_lines") == 1 and m is not None and (m[1] in WON) == (r.get("counted") is True)


def side_word(deg: float | None) -> str:
    if deg is None or abs(deg) < SAME_DEG:
        return "Two men"
    return "Killer LEFT" if deg > 0 else "Killer RIGHT"


def side_said(r: dict) -> bool:
    """A rep row: a two-bot one's sentence before it; no other rep has one. The staged rep must have one."""
    said = r.get("two_hud")
    if said is None:
        return not r.get("test_other")
    if r.get("other") is not True or not isinstance(said, str):
        return False
    if r.get("stop_check") or said == r.get("aim_hud"):
        return True
    return re.fullmatch(rf"{side_word(r.get('killer_side_deg'))}: \d+/\d+", said) is not None


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    return [(CHECK, bool(reps) and all(one_sentence(r) for r in reps)),
            (SIDE, bool(reps) and all(side_said(r) for r in reps))]
