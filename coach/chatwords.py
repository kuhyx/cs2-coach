"""A chat message with no words is noted, never answered (idea 1798457114-5).

Review 1798457114: he sent a single backslash in the smokes drill. It got "got it", 11 s of "Claude: thinking…" on
the HUD and a reply about it. A message with no letter or digit in any script (Polish letters are letters) is a slip
of a key: DrillCore's Chat.cs writes its row and stops (ChatWords.cs Has, the same rule), and coach.drillchat logs
one that reaches it anyway (an older plugin build) with no reply, so it never waits as unanswered.
"""
from __future__ import annotations

import unicodedata

HUD = 40                         # characters of the HUD's one line (ChatHud.cs BigLine)
ROOM = HUD - len("Claude: ")     # those left for the reply's start
REVIEW = "A chat row with no letter or digit is a slip of a key: say nothing of it. "
RULE = (f"His HUD shows only your first sentence, at most {ROOM} characters of it, so open with a sentence that short "
        "that makes sense alone. ")


def has(text: object) -> bool:
    """`text` has a letter or a digit, in any script (.NET's Rune.IsLetterOrDigit)."""
    kinds = {unicodedata.category(c) for c in str(text or "")}
    return "Nd" in kinds or any(k[0] == "L" for k in kinds)
