"""The key recorder's heartbeat (idea 1798138088-1): coach.inputrec writes FILE every BEAT_S while CS2 runs,
keys pressed or not, so 0 shots with a beat (nobody played) differs from 0 shots without one (nothing
was recorded). coach.keyrec reads it.

{"t": last beat, "start": this recording's start, "n": its events so far, "up": [[from, to], ...]}: "up" holds
the spans it ran without a gap over DOWN_S, a day back and always the last one before now's.

In data/, not inputs/: cs2-coach-ingest.path watches that folder and would run the ingest on every beat.
Standard library and coach.paths only: the recorder must not depend on the rest of the coach.
"""
from __future__ import annotations

import json

from coach.paths import ROOT

FILE = ROOT / "data" / "inputrec_beat.json"
BEAT_S = 5.0
DOWN_S = 30.0       # this long without a beat: the recorder is down
KEEP_S = 24 * 3600


def spans() -> list[list[float]]:
    """When the recorder ran, oldest first ([]: no beat ever, or an unreadable file)."""
    try:
        return [[float(lo), float(hi)] for lo, hi in json.loads(FILE.read_text())["up"]]
    except (OSError, ValueError, KeyError, TypeError):
        return []


def beat(start: float, n: int, now: float) -> None:
    """The recorder runs at `now`, `n` events since `start`. Never raises: no beat may stop the recording."""
    up = spans()
    if up and now - up[-1][1] <= DOWN_S:
        up[-1][1] = max(now, up[-1][1])
    else:
        up.append([now, now])
    up = [s for s in up[:-2] if s[1] >= now - KEEP_S] + up[-2:]
    try:
        FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps({"t": now, "start": start, "n": n, "up": up}))
        tmp.replace(FILE)
    except OSError:
        pass
