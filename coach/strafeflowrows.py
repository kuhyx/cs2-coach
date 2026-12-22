"""Counter-strafe flow: the plugin's rows so far, from its results.jsonl on the server (it keeps
every session's). Moved out of coach.strafeflow, which re-exports past_rows (that file is near the
15000 byte limit)."""
from __future__ import annotations

import json


def past_rows(drill: str = "flow") -> list[dict]:
    """The plugin's rows so far (its results.jsonl keeps every session's); `drill`: whose (coach.strafegoal: strafe)."""
    from coach import serverdrills   # serverdrills imports coach.strafeflow
    try:
        lines = (serverdrills.folder(drill) / "results.jsonl").read_text().splitlines()
    except OSError:
        return []
    out = []
    for ln in lines:
        try:
            r = json.loads(ln)
        except ValueError:
            continue
        if isinstance(r, dict):
            out.append(r)
    return out
