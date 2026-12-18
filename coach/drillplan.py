"""drills/drills.json, the plan, read whole: its "drills" list names each drill by id, and a drill's
entry is its own file, drills/drill/<id>.json, so no file outgrows the 15000-byte limit (CLAUDE.md).
An entry may still be the drill itself, a dict (the tests' temp plans). Read it through read() only.
"""
from __future__ import annotations

import json
from pathlib import Path

from coach.paths import ROOT

DRILLS = ROOT / "drills" / "drills.json"


def read(path: Path = DRILLS) -> dict:
    """The plan at `path` with every drill entry in full, in plan order (OSError / ValueError as json's)."""
    p = json.loads(path.read_text())
    p["drills"] = [json.loads((path.parent / "drill" / f"{d}.json").read_text()) if isinstance(d, str) else d
                   for d in p.get("drills", [])]
    return p
