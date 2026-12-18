"""The plugin's clock: played.json in a server drill's folder, written each coach tick (coach.practice),
so the plugin counts the minutes the coach counts (DrillCore Played.cs)."""
from __future__ import annotations

import json

from coach import serverdrills


def write(a: dict, ev: dict, now: float) -> None:
    """played.json for the running session's plugin: the minutes counted the coach's way (kuhy,
    2026-12-18: "minutes and time should ALWAYS be counted EVERYWHERE the SAME WAY, on map ...").
    "active_min": minutes with input on the map so far (the session ends on these, its "timeup");
    "before": those before "minute" (the minute of now): the plugin counts on from that minute's
    start, as if he plays on, so its clock runs smoothly and stops while he is idle."""
    if not (sid := a.get("server")) or not serverdrills.get(str(a.get("drill"))):
        return
    minute = int(now // 60)
    body = {"session": sid, "active_min": ev["active_min"], "before": ev["active_min"] - bool(ev.get("this_min")),
            "minute": minute, "t": round(now, 1)}
    f = serverdrills.folder(str(a["drill"])) / "played.json"
    try:
        tmp = f.with_suffix(".tmp")
        tmp.write_text(json.dumps(body, separators=(",", ":")))
        tmp.replace(f)
    except OSError:
        pass  # no server folder: the plugin keeps its own clock
