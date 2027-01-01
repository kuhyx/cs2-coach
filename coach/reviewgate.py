"""Which ended sessions get a review (coach.sessionreview.queue).

skip(): a session shorter than MIN_S, or a drill session that never reached its map (evidence.seen_map false) and
has no row of his, gets none (review of 1797797601: 82 s, 0 min on the map, 0 shots, no rows and no frames still got a
full review, past the 60 s minimum). The plugin's "ready" row is not his: it writes it as it loads, before he joins
(review 1798830540: a trade start he never got into, 71 s, got a full review for that one row); a chat, bug, skip or
rep row still earns one. A server drill's start like that, MIN_S or longer, gets one fixed line instead. A match
no-show keeps its review (idea 1797685834-3: it says why). A match idle on its map gets coach.matchidle.line instead
(review 1798138088); one without a key log only when nothing else shows play.
"""
from __future__ import annotations

import time

from coach import matchidle, startsaw


def _secs(rec: dict) -> float:
    return (rec.get("ended") or 0) - (rec.get("started") or 0)


def unplayed(rec: dict) -> bool:
    """A drill session (no match) that never reached its map and has no row but its plugin's "ready"."""
    return rec.get("drill") != "match" and (rec.get("evidence") or {}).get("seen_map") is False \
        and all(r.get("event") == "ready" for r in rec.get("rows") or [])


def skip(rec: dict | None, min_s: float) -> bool:
    if not rec or _secs(rec) < min_s:
        return True
    return bool(matchidle.line(rec)) or unplayed(rec)


def head(rec: dict) -> dict:
    """What every review file of a session starts with (its id: coach.sessionreview.sid)."""
    return {"id": str(int(rec.get("started") or 0))} | {k: rec.get(k) for k in ("drill", "date", "started")}


def _no_start(rec: dict, min_s: float) -> str | None:
    """An unplayed server drill's line (None: played, shorter than min_s, or no server drill)."""
    ev = rec.get("evidence") or {}
    if not unplayed(rec) or "server_ready" not in ev or _secs(rec) < min_s:
        return None
    what = "Left before the map" if ev.get("joined") else "Never joined"  # history's quit_before_map / no_join
    server = "server ready" if ev["server_ready"] else "server not ready"
    n = ev.get("rejoins") or 0
    return f"{what}: {ev.get('elapsed_s') or _secs(rec):.0f} s, {server}, {n} restart{'' if n == 1 else 's'}{startsaw.words(rec)}."


def fixed(rec: dict, min_s: float) -> dict | None:
    """The finished review file of a skipped session that gets one fixed line (None: it gets no file)."""
    ln = matchidle.line(rec) or _no_start(rec, min_s)
    return head(rec) | {"status": "done", "review": {"summary": ln}, "made": time.time()} if ln else None
