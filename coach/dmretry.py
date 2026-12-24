"""A DM's queue retries, for its line in coach.history.

A DM start that never reached the map and ended within RETRY_S writes no line (review
1797514568: five such drops, 6 to 75 s, before one real session): it is a queue retry, kept in
RETRIES next to the history until the day's next DM line, which carries them as
"queue_retries" (how many) and "queue_retry_s" (their seconds).

Each DM start off the map says how the coach's queue stood as he left (coach.dmqueue.state,
review 1797520982: four drops 26 to 75 s and no telling a failed queue from his quit): a
"no_queue" line has "queue_state", the retries "queue_retry_states" ({state: how many}); "none":
no queue ran for it. The log says it too.

`hist` is the history file's path everywhere here.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

from coach import dmqueue

RETRY_S = 120   # a DM start off the map shorter than this: a queue retry, no line
RETRIES = "dm_retries.json"
log = logging.getLogger(__name__)


def seconds(drill: object, ev: dict | None) -> float | None:
    """A queue retry's seconds: a DM start that never reached the map, ended within RETRY_S."""
    e = (ev or {}).get("elapsed_s")
    if drill == "dm" and ev and ev.get("seen_map") is False and isinstance(e, (int, float)) and e < RETRY_S:
        return float(e)
    return None


def queue(a: dict) -> str:
    """How the coach's DM queue stood for this session (coach.dmqueue.state): 'queued' (searching:
    he left), 'trying' (still clicking), 'timeout' / 'aspect' / 'error' (it failed), 'none'."""
    started = a.get("started")
    return (dmqueue.state(float(started)) if isinstance(started, (int, float)) else None) or "none"


def pending(hist: Path) -> dict:
    """The queue retries not yet on a DM line: {"date", "n", "s", "q"} ({}: none)."""
    try:
        r = json.loads(hist.with_name(RETRIES).read_text())
    except (OSError, json.JSONDecodeError):
        return {}
    return r if isinstance(r, dict) else {}


def add(hist: Path, day: object, secs: float, q: str) -> None:
    """One more queue retry today, with its queue state (another day's are dropped)."""
    r = pending(hist)
    r = r if r.get("date") == day else {"date": day, "n": 0, "s": 0}
    r["n"], r["s"] = int(r.get("n") or 0) + 1, round(float(r.get("s") or 0) + secs)
    qs = q0 if isinstance(q0 := r.get("q"), dict) else {}
    r["q"] = qs | {q: int(qs.get(q) or 0) + 1}
    try:
        hist.parent.mkdir(parents=True, exist_ok=True)
        hist.with_name(RETRIES).write_text(json.dumps(r))
    except OSError:
        log.exception("history: cannot write %s", RETRIES)


def fields(hist: Path, day: object) -> dict:
    """What `day`'s DM line carries of them ({}: no retry that day)."""
    r = pending(hist)
    if r.get("date") != day or not r.get("n"):
        return {}
    return {"queue_retries": r["n"], "queue_retry_s": r.get("s")} | ({"queue_retry_states": r["q"]} if r.get("q") else {})


def taken(hist: Path) -> None:
    """On a DM line now, or another day's: gone."""
    hist.with_name(RETRIES).unlink(missing_ok=True)
