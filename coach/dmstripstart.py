"""His moving-share line over CS2 for every DM session, however it was started (kuhy, 2026-12-21:
"I do not see on screen moving first shots N % line", "not the next time I start dm I want it now"):
coach.practice.start launches tools/dmstrip.py, which ends when no DM session runs; a second one
exits at once (its lock)."""
from __future__ import annotations

import os
import subprocess
import sys

from coach.paths import ROOT

# the system Python: its Tk 8.6 draws the strip's font at size; the venv's Tk 9 shows it tiny
PYTHON = "/usr/bin/python3" if os.access("/usr/bin/python3", os.X_OK) else sys.executable
LOG = ROOT / "data" / "dmstrip.log"  # the strip's stdout, his console: each shot's key, stop and ms (coach.dmlast.detail)


def after(a: dict) -> dict:
    """A started session `a`, returned: a DM one gets its strip."""
    if a.get("drill") == "dm":
        launch()
    return a


def launch() -> None:
    try:
        with LOG.open("a") as log:
            subprocess.Popen([PYTHON, str(ROOT / "tools" / "dmstrip.py")], cwd=ROOT, env={"DISPLAY": ":0", **os.environ},
                             stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    except OSError:
        pass  # no strip is no reason to fail the start
