"""His moving-share line over CS2 for every DM session, however it was started (kuhy, 2026-12-21:
"I do not see on screen moving first shots N % line", "not the next time I start dm I want it now"):
coach.practice.start launches tools/dmstrip.py, which ends when no DM session runs; a second one
exits at once (its lock).

A coach update must not kill it (idea 1798638284-0): run.sh restarts cs2-coach-gui.service for new
code mid-session, the strip was that service's child and died with it, and he played about 55 of 152
first shots without it. So it runs in a scope of its own (cs2ctl.OWN_SCOPE, as coach.dmqueue's queue),
and a coach that starts (coach.gui) launches it again for a DM session still running (resume), for a
strip that is gone anyway. A strip that lived through the restart keeps its old code until it ends and
is not replaced: what it asks the coach comes from a new process each poll (coach.practice --live), and
a restart must not cost him the line or its last 5 shots."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time

from coach import cs2ctl
from coach.paths import ROOT

# the system Python: its Tk 8.6 draws the strip's font at size; the venv's Tk 9 shows it tiny
PYTHON = "/usr/bin/python3" if os.access("/usr/bin/python3", os.X_OK) else sys.executable
LOG = ROOT / "data" / "dmstrip.log"  # the strip's stdout, his console: each shot's key, stop and ms (coach.dmlast.detail)


def after(a: dict) -> dict:
    """A started session `a`, returned: a DM one gets its strip."""
    if a.get("drill") == "dm":
        launch()
    return a


def resume(a: dict | None, max_s: float) -> None:
    """The coach has started with the session `a` on disk: a DM one still running (not scored, not
    older than `max_s`, after which the coach drops it) gets its strip back."""
    if a and a.get("stage") != "score" and time.time() - a.get("started", 0) <= max_s:
        after(a)


def display() -> dict[str, str]:
    """DISPLAY and XAUTHORITY as his desktop session has them now. The coach's own are from its start, and
    an X restart may have changed them since (2026-12-30: "Invalid MIT-MAGIC-COOKIE-1 key")."""
    try:
        out = subprocess.run(["systemctl", "--user", "show-environment"], capture_output=True, text=True,
                             timeout=5, check=False).stdout
    except (OSError, subprocess.TimeoutExpired):
        return {}
    pairs = (ln.partition("=") for ln in out.splitlines())
    return {k: v for k, _, v in pairs if k in ("DISPLAY", "XAUTHORITY")}


def launch() -> None:
    scope = cs2ctl.OWN_SCOPE if shutil.which("systemd-run") else []
    try:
        with LOG.open("a") as log:
            subprocess.Popen([*scope, PYTHON, str(ROOT / "tools" / "dmstrip.py")], cwd=ROOT, env={"DISPLAY": ":0", **os.environ, **display()},
                             stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    except OSError:
        pass  # no strip is no reason to fail the start
