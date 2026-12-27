"""A round review read on the phone while the PC was out of reach (the app's app/lib/offline/phone_read.dart):
Claude on the phone, else its small model. Only the reading moves there; drill ideas, demos and video stay here.
The small model's read is shown as its own, never counted as the coach's (roundreview.coach_read).

tools/phone_prompt.py writes these prompts into the app (app/lib/data/round_prompt.g.dart), so they have one source
with the desktop's (coach.roundreview). The app sends the reading back with the review ("feedback", "read_by"), and
from_phone() keeps it: the PC never reads such a review again, it only adds the drill ideas (coach.roundideas).
"""
from __future__ import annotations

import time

from coach import roundreview, throwrule

READERS = ("phoneClaude", "phoneModel")  # phone_claude's AnsweredBy names
TEXTS = ("feedback", "read", "plan")  # all three must hold words
LISTS = ("corrections", "lessons")
SCHEMA = {"type": "object", "additionalProperties": False, "required": [*TEXTS, *LISTS],
          "properties": {**{k: {"type": "string"} for k in TEXTS},
                         **{k: {"type": "array", "items": {"type": "string"}} for k in LISTS}}}
SHAPE = '{"feedback": str, "read": str, "plan": str, "corrections": [str], "lessons": [str]}'
SYSTEM = (roundreview.INTRO + roundreview.REPEAT + throwrule.THROWS
          + f" Answer with ONE JSON object only, no prose around it, shaped: {SHAPE}")
# the small model: short, and no numbers of its own
LOCAL_SYSTEM = ("You are a CS2 coach. The player died in one round and wrote what he will do instead (note). "
                "answers: his pick, what the demo shows, the verdict. flag: why the round was flagged. Say in "
                "short plain sentences whether his plan is a good idea and what to correct. Use only the numbers "
                f"given. Answer with ONE JSON object only, shaped: {SHAPE}")
LOCAL_CHARS = 4000  # the small model's brief: about 1100 tokens


def from_phone(feedback: object, read_by: object) -> dict | None:
    """The stored feedback of a review the phone read; None (the PC reads it) unless it is a whole reading."""
    if read_by not in READERS or not isinstance(feedback, dict):
        return None
    out = {k: roundreview._text(feedback.get(k)) for k in TEXTS}
    if not all(isinstance(feedback.get(k), str) and out[k] for k in TEXTS):
        return None
    return {"status": "done", "made": time.time(), "by": read_by, **out,
            **{k: roundreview._texts(feedback.get(k)) for k in LISTS}, "drill_changes": [], "builds_on": [], "ideas_due": True}
