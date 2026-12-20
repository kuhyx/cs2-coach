"""The chat reply reads the live session's map (idea 1797685314-3, review 1797685314: the in-game replies said
"the map reads as None, no routes" while the peeks session was running on de_dust2).

DrillCore's Chat.cs writes the Session's id and map into each chat_in.jsonl row, but a plugin with no session
of its own (the line reached a copy, or the session was not up yet) writes null for both, and the reply then
talked about "None". The server runs one drill's session at a time (serverdrills.write_session removes the
others' session.json), so a row without them takes the live session.json's drill, id and map. A row with its own
keeps them. The reply row carries "session" and "drill" too, for the next idea (show a reply only in the drill
that asked: the plugin reads only "text" today).
"""
from __future__ import annotations

import json
from pathlib import Path

from coach import serverdrills


def live() -> dict | None:
    """{"drill", "session", "map", "folder"} of the drill whose session.json is up on the server now, else None."""
    best: tuple[float, dict] | None = None
    for d in serverdrills.DRILLS:
        f = serverdrills.folder(d) / "session.json"
        try:
            s = json.loads(f.read_text())
            at = f.stat().st_mtime
        except (OSError, ValueError):
            continue
        if isinstance(s, dict) and s.get("id") and s.get("map") and (best is None or at > best[0]):
            best = at, {"drill": d, "session": str(s["id"]), "map": str(s["map"]), "folder": serverdrills.folder(d)}
    return best[1] if best else None


def resolve(drill: str, folder: Path, m: dict) -> tuple[str, Path, dict]:
    """(drill, its folder, the row) the reply is about: the row's own session and map, else the live session's."""
    if m.get("session") and m.get("map"):
        return drill, folder, m
    now = live()
    if now is None:
        return drill, folder, m
    return now["drill"], now["folder"], {**m, "session": now["session"], "map": now["map"], "drill": now["drill"]}
