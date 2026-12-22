"""A short spray session asks for its rung too (idea 1797789708-0).

Review 1797789708: a 59-minute session ended short, so coach.session_end.finish took the partial
path before the score prompt, and he confirmed no rung. Now a short session that paid the lock
minutes asks for the rung the same way a logged one does: the prompt is filled in with the rung
measured from Recoil Master's chat lines (coach.rmladder), he confirms or corrects it, and it goes
to the ladder's gun's pointer (coach.rmgun.save). No tracker row: the drill stays open for the day.
The evidence is not frozen (no "score" stage): cancel the prompt and the session runs on.
"""
from __future__ import annotations

from coach import rmgun
from coach.launch import PracticeError


def save(d: dict, ev: dict, value: object = None) -> None:
    """Keep the short session's rung: ask for it first (PracticeError "score") when the drill is
    the spray ladder and asks, else save the measured clears as they are."""
    from coach.gui_data import BadRequest
    if d.get("metric") != "rungs_cleared" or not ev.get("ask_score"):
        rmgun.save(d, ev)
        return
    if value in (None, ""):
        raise PracticeError("score", ev)
    try:
        v = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError) as e:
        raise BadRequest("value") from e
    rmgun.save(d, ev, v)
