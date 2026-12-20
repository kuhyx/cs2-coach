"""Is the plugin on his server the coach's build, before he plays? (review 1797770943, idea 1797770943-1)

Review 1797770943: 5 minutes, 33 reps and 15 trades ended "stale_plugin", unverified: the server ran build
b870a7ab1284 of TradeDrill, the code was a9eb07d1ac0d. coach.pluginbuild (idea 1797609176-2) only knows it from
the plugin's ready row, once he is on the server, and those minutes still pay the lock.

So coach.launch.target asks first: tools/peekserver/install.sh writes the build id it deployed next to the
DLL (<Plugin>/<Plugin>.build); a DLL deployed before that file existed is read for its DrillBuild metadata
(the id is in its bytes). Another build than coach.pluginbuild.source_id of the checkout: no server session.
One desktop notification says so ("run e2e.py --deploy": nothing here rebuilds or redeploys, a plugin
reaches his server only after every check passed, CLAUDE.md), and the block runs on the drill's console
version (trade: a retake or deathmatch, staying close to a teammate), which the plugin's rows don't score.
"""
from __future__ import annotations

import logging
import re
from pathlib import Path

from coach import peekserver, pluginbuild, pluginready, serverdrills

log = logging.getLogger(__name__)
BUILD = re.compile(rb"DrillBuild.([0-9a-f]{12})")   # the -p:DrillBuild assembly metadata in the DLL


def deployed(dll: Path) -> str | None:
    """The build id of the deployed DLL: its .build file, else its metadata ("" none); None: no DLL."""
    if (stamp := dll.with_suffix(".build")).is_file():
        return stamp.read_text().strip()
    if not dll.is_file():
        return None
    found = BUILD.findall(dll.read_bytes())
    return found[-1].decode() if found else ""


def stale(drill_id: str) -> dict | None:
    """{"plugin", "deployed", "source"} when the drill's CHECKED plugin is deployed from other sources."""
    if not (sd := serverdrills.get(drill_id)) or sd.plugin not in pluginbuild.CHECKED:
        return None
    have, want = deployed(peekserver.plugin(drill_id)), pluginbuild.source_id(sd.plugin)
    return {"plugin": sd.plugin, "deployed": have, "source": want} if have is not None and have != want else None


def ok(drill_id: str) -> bool:
    """The server session may start; otherwise he is told why, and the caller takes the console version."""
    if not (s := stale(drill_id)):
        return True
    p, d, src = s["plugin"], s["deployed"] or "(none)", s["source"]
    log.warning("%s deployed %s, source %s: console version", p, d, src)
    pluginready._send(f"{p} changed since its last deploy",
                      f"{p} changed since its last deploy (deployed {d}, source {src}): run e2e.py --deploy. "
                      "This block is the offline version: a retake or deathmatch, staying close to a teammate.")
    return False
