"""A problem he reports in chat is acknowledged and logged, never explained away (idea 1797770120-1).

Review 1797770120: in the nades drill on de_inferno he wrote 7 lines about not being able to jump at T A Site
("I just cannot jump", "its like i ma stuck in this place"). Claude's replies said "Got it, I believe you" and
"Not stuck, it paused because you stopped moving" while he was typing to it; he answered "no you robot ... fix
it". About 91 s of the session's 114.7 s idle went into that.

So a line that names a problem (BUG: can't, cannot, stuck, broken, bug, doesn't work, fix it ...) is not sent
to Claude. Its reply is fixed: his own words, where he was, and what was done with it (logged for the fix with
his player state), never a question back and never a word about a pause. DrillCore's Bug.cs matches the same
words (the same pattern, tests/test_chatbug.py checks it) and writes a row {"event": "bug", "text", "hud",
"pawn", "at"} in results.jsonl with the pawn at that tick (move type, on ground, vz, duck amount) and the drill's
spot and try, which the session review reads (REVIEW). The pawn and the spot go into the chat_in line too, so his
chat log (data/chat.jsonl) has them with the reply: the log row gets "bug": true, "pawn", "at" and "last_rep".

Not said: "throws where the server stops your jump won't count". Nothing here can promise that (idea
1797770120-0, in the flash lineups drill, traces the stuck jump itself); the reply says only what was done.
"""
from __future__ import annotations

import re

# the same pattern is in plugins/DrillCore/Bug.cs (Names), as is: keep them equal
BUG = r"(?i)\b(can[’']?t|cannot|can not|stuck|broken|bug\w*|(do(es)?n[’']?t|do(es)?\snot|not) work(ing|s)?|fix (it|this|that|the))\b"
WORDS = 200        # characters of his line quoted back
LABEL = 60         # characters of the spot's name
RULE = ("Never question what he reports and never tell him a pause or PAUSED came from him standing still: he may "
        "have been typing to you. ")
REVIEW = "Rows with event 'bug' are problems he reported, with his pawn then: fix each in a drill_change. "


def is_bug(text: object) -> bool:
    """`text` names a problem with the drill (BUG)."""
    return isinstance(text, str) and re.search(BUG, text) is not None


def last_rep(rows: list[dict]) -> dict | None:
    """{"spot", "label", "try"} of his last rep: the try is how many reps that spot has had this session."""
    reps = [r for r in rows if not r.get("event") and r.get("label")]
    if not reps:
        return None
    r = reps[-1]
    tries = sum(x.get("spot") == r.get("spot") for x in reps) if r.get("spot") is not None else None
    return {"spot": r.get("spot"), "label": " ".join(str(r["label"]).split()), "try": r.get("try") or tries}


def _cut(s: str, n: int) -> str:
    s = " ".join(s.split())
    return s if len(s) <= n else s[:n - 1].rstrip() + "…"


def reply(text: str, at: dict | None) -> str:
    """His problem in his own words, his last rep, what was done; no question, no explanation."""
    last = f" (last rep: {_cut(at['label'], LABEL)})" if at else ""
    return (f"Logged as a bug: \"{_cut(text, WORDS).rstrip('.!?')}\"{last}. Your player state from that moment is "
            "saved with it for the fix and your session review.")


def take(rows: list[dict], m: dict) -> tuple[str, dict] | None:
    """(the reply, the log row's note) when chat line `m` names a problem, else None (Claude answers it). `rows`:
    the session's rows, for his last rep; the line itself carries the pawn and the spot and try (Bug.cs)."""
    text = m.get("text")
    if not is_bug(text):
        return None
    last = last_rep(rows)
    return reply(str(text), last), {"bug": True, "last_rep": last}
