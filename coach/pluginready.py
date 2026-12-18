"""Is the drill's plugin running? Its ready row says so (review 1797520644, idea 1797520644-0).

The counter-strafe flow session of 2026-12-17 spent 103 s on a map where StrafeFlow never ran
(server null: the console fallback; no HUD, a USP-S instead of the AK, W worked), and neither the
coach nor he found out until the review. A plugin with ServerDrill.ready_row writes
{"event": "ready"} to its results.jsonl as soon as it loads with a session (StrafeFlow.OnSession).
He on the drill map READY_S with no ready row of this session: the plugin is not running. The
coach then says so once on the desktop ("StrafeFlow isn't running: relaunch from the coach"),
the evidence says "no_plugin", and a session that ends unverified is recorded as "no_plugin",
not "dropped" or "partial" (coach.history): no failed attempt against him (coach.review). The
minutes he played still pay the lock.
"""
from __future__ import annotations

import subprocess
import time
from collections.abc import Callable

from coach import pluginbuild, serverdrills

READY_S = 15.0  # s on the drill map with no ready row: the plugin is not running


def checked(drill: str) -> serverdrills.ServerDrill | None:
    """The drill's server drill if its plugin writes a ready row (else nothing to check)."""
    sd = serverdrills.get(drill)
    return sd if sd and sd.ready_row else None


def ready(a: dict) -> bool:
    """The plugin wrote its ready row for this session (none without a server: the console fallback)."""
    sid = a.get("server")
    return bool(sid) and any(r.get("event") == "ready" for r in serverdrills.rows(a["drill"], sid))


def evidence(a: dict, ev: dict, now: float) -> dict:
    """{"no_plugin": bool} for a checked drill once he is on its map ({} otherwise): on the map
    READY_S (from his first moment on it) and still no ready row."""
    if not checked(a["drill"]) or not ev.get("seen_map") or not ev.get("wins"):
        return {}
    return {"no_plugin": now - ev["wins"][0][0] >= READY_S and not ready(a)}


def warn(a: dict, ev: dict, save: Callable[[dict], None]) -> bool:
    """Once per session: the desktop notification that the plugin is not running, or runs an old build
    (coach.pluginbuild: "OLD PLUGIN"). True if sent."""
    if pluginbuild.warn(a, ev, save, _send):
        return True
    if not ev.get("no_plugin") or a.get("no_plugin_t") or not (sd := checked(a["drill"])):
        return False
    a["no_plugin_t"] = time.time()
    save(a)
    _send(f"{sd.plugin} isn't running: relaunch from the coach",
          "You are on the map but the drill is not: no cues, no score. Quit and start it again in the coach.")
    return True


def _send(head: str, body: str) -> None:
    try:
        subprocess.run(["notify-send", "-a", "cs2-coach", "-u", "critical", "-i", "applications-games", head, body],
                       timeout=5, check=False)
    except (OSError, subprocess.TimeoutExpired):
        pass
