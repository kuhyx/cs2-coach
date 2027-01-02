"""A drill change he asks for in game chat that no switch does (coach.drillswitch): the builder's next job, at once.

kuhy, 2027-01-02: "make it so you CAN change the drill from this chat", "I want it built". add() puts it in
data/chat_ideas.json; coach.ideas lists those before every review's ideas and its board task is told at once
(start()). He asked himself, so the one-change-a-review limit (coach.onechange) is not for these.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time

from coach.paths import main_root

FILE = main_root() / "data" / "chat_ideas.json"  # from a worktree too, as drillchat.LOG
SAYS = "He asked for it himself in game chat, mid drill"


def changes() -> list[dict]:
    """His asks, oldest first, as coach.ideas takes them."""
    try:
        rows = json.loads(FILE.read_text())
    except (OSError, ValueError):
        return []
    return [r for r in rows if isinstance(r, dict) and r.get("id")] if isinstance(rows, list) else []


def add(drill: str, change: object, text: str) -> str | None:
    """Claude's {"title", "change"} for his line `text` as an idea; its id, or None (not a change)."""
    from coach import ideas  # it imports this module
    if not isinstance(change, dict) or not change.get("title") or not change.get("change"):
        return None
    old = changes()
    new = {"drill": drill, "title": str(change["title"]).strip(), "change": str(change["change"]).strip(),
           "why": f"{SAYS}: {json.dumps(text, ensure_ascii=False)}"}
    for c in old:
        if ideas.same(new, c) and time.time() - c.get("t", 0) < 3600:
            return str(c["id"])  # the same ask again within the hour: it is being built
    i = f"{int(time.time() * 1000)}-0"  # digits-digits: what a commit marks done (coach.ideamarks)
    FILE.parent.mkdir(parents=True, exist_ok=True)
    part = FILE.with_suffix(".part")
    part.write_text(json.dumps([*old, new | {"id": i, "t": time.time()}], indent=1, ensure_ascii=False))
    part.replace(FILE)
    return i


def start() -> None:
    """Tell the builder now (coach.ideas.ensure; its 30 min timer is the fallback), not waited for: he is mid drill."""
    subprocess.Popen([sys.executable, "-m", "coach.ideas"], cwd=main_root(), start_new_session=True,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
