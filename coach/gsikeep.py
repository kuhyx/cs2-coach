"""Which GSI posts go into the session's samples (review 1798639876: the dead-click check judged 19
clicks just before a death, all "unknown", as posts came at most every 0.5 s; cs2ctl's "throttle" is
now 0.1). Every reader parses the whole samples file on each look, so it must not grow with the post
rate: a post is kept when it changes what a reader goes by (KEYS; not money), and one every KEEP_S.
A sample's "wait" (coach.gsiclock) is no change, but a new longest one is kept: evidence "gsi_wait_s".

A kept change also writes the last post left out before it. coach.dmlate calls a click "dry" only on
a post after it that still has the same rounds, and the newest such post before the death post is
that proof: the score then judges as if it had every post, as the strip does (it reads them all)."""
from __future__ import annotations

import json
from pathlib import Path

KEEP_S = 0.5  # an unchanged post this long after the last kept one is kept
KEYS = ("hp", "ammo", "gun", "kills", "deaths", "rk", "rhs", "map", "mode", "phase", "round", "me", "activity", "team")
_last: dict = {}  # "of": (file, session), "kept": the last post written, "out": the one left out since, "wait"


def append(path: Path, session: float | None, s: dict) -> None:
    """Add post `s` to the samples file `path` of the session started at `session`, or hold it back.
    The caller holds coach.practice.LOCK."""
    if _last.get("of") != (path, session):
        _last.clear()
        _last["of"] = (path, session)
    kept, out = _last.get("kept"), _last.pop("out", None)
    if kept is None:
        rows = [s]
    elif any(s.get(k) != kept.get(k) for k in KEYS):
        rows = [out, s] if out else [s]
    elif s["t"] - kept["t"] >= KEEP_S or s.get("wait", 0) > _last["wait"]:
        rows = [s]
    else:
        _last["out"] = s
        return
    with path.open("a") as f:
        f.writelines(json.dumps(r) + "\n" for r in rows)
    _last["kept"], _last["wait"] = s, max(s.get("wait", 0), _last.get("wait", 0))
