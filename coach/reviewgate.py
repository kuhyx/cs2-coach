"""Which ended sessions get a review (coach.sessionreview.queue).

skip(): a session shorter than MIN_S, or a drill session that never reached its map (evidence.seen_map false) and
has no rep rows, gets none (review of 1797797601: 82 s, 0 min on the map, 0 shots, no rows and no frames still got a
full review, past the 60 s minimum). A match no-show keeps its review (idea 1797685834-3: it says why). A match idle on
its map gets coach.matchidle.line instead (review 1798138088); one without a key log only when nothing else shows play.
"""
from __future__ import annotations

import time

from coach import matchidle


def skip(rec: dict | None, min_s: float) -> bool:
    if not rec or (rec.get("ended") or 0) - (rec.get("started") or 0) < min_s:
        return True
    if matchidle.line(rec):
        return True
    return rec.get("drill") != "match" and (rec.get("evidence") or {}).get("seen_map") is False \
        and not rec.get("rows")


def head(rec: dict) -> dict:
    """What every review file of a session starts with (its id: coach.sessionreview.sid)."""
    return {"id": str(int(rec.get("started") or 0))} | {k: rec.get(k) for k in ("drill", "date", "started")}


def fixed(rec: dict) -> dict | None:
    """The finished review file of a skipped session that gets one fixed line (None: it gets no file)."""
    ln = matchidle.line(rec)
    return head(rec) | {"status": "done", "review": {"summary": ln}, "made": time.time()} if ln else None
