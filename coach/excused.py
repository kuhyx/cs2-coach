"""What the week did not ask of a day when he started it: {day: minutes}, in the plan as "excused" (coach.gui_data).

kuhy, 2026-12-30: Counter-strafe asked 16 of its 39 minutes, he played the 16, then an hour of Friday's spray filled
the lock's bank, the bank paid Thursday and Friday, and their minutes made Wednesday ask 23 more ("I am pretty sure i
did counter strafe"). A day he has begun never asks again what it was excused of (coach.weekhours.excuse).
"""
from __future__ import annotations

import json
import threading
from datetime import date, timedelta

from coach.paths import ROOT

FILE = ROOT / "data" / "excused.json"
KEEP_DAYS = 7  # only the running week's days are ever asked
_lock = threading.Lock()  # the GUI server starts drills and takes phone answers on threads


def load() -> dict[str, int]:
    try:
        d = json.loads(FILE.read_text())
    except (OSError, ValueError):
        return {}
    return {k: v for k, v in d.items() if isinstance(v, int)} if isinstance(d, dict) else {}


def keep(day: date, minutes: int, begun: bool) -> None:
    """`day` is started with `minutes` of it not asked; `begun`: some of it is played, so what was kept still holds."""
    with _lock:
        d, iso = load(), day.isoformat()
        minutes = max(minutes, d.get(iso, 0) if begun else 0, 0)
        if minutes == d.get(iso, 0):
            return
        oldest = (date.today() - timedelta(days=KEEP_DAYS)).isoformat()
        d = {k: v for k, v in (d | {iso: minutes}).items() if k >= oldest}
        FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(d))
        tmp.replace(FILE)
