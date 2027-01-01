"""When the join link goes: as soon as CS2 says it is at its menu (idea 1798830694-0).

Review 1798830694: CS2 was posting GSI from outside any map 54 s after the start and the server saw no
connect. The joiner (coach.launch --join) waited for CS2's window, sent 8 s later and then every 20 s.
Now a CS2 just started gets the link MENU_DELAY after its first GSI post with no map (data/last_gsi.json),
window or not; with no post MENU_WAIT_S after its window, the link goes anyway. While the newest post
still shows the menu, the link is sent again every RESEND_S. A map after the menu ends the links; the
session's end kills the joiner (coach.rejoin.stop_joins).

A map loading may still read as "no map" in GSI, and a second link might restart that load (not tested on
his CS2). So once the drill server's console shows a client connecting, no link goes for HOLD_S. The lines
are coach.startsaw's, a network peer's handshake as his own join printed it (2027-01-01); bots and GOTV have
none, and a refused connect holds nothing.
"""
from __future__ import annotations

import json
import logging
import os
import time
from collections.abc import Callable

from coach import cs2procs, dmqueue, peekserver, startsaw

MENU_DELAY = 1.0    # s after the menu post
RESEND_S = 8.0      # s between links while CS2 stays at its menu
MENU_WAIT_S = 20.0  # s after the window with no menu post: join anyway
JUST_S = 180.0      # a CS2 up for less was just started (the server may boot for 120 s after it)
HOLD_S = 30.0       # s without a link once the server saw him connecting
SPAN_S = 120.0      # s of links after the first (what 6 links 20 s apart covered)
LINKS = 20          # never more than this
POLL_S = 0.5
log = logging.getLogger(__name__)


def started_at() -> float | None:
    """When his CS2's process started (wall time); None: none runs."""
    for pid in cs2procs.his():
        try:  # field 22 of stat, after the "(name)": clock ticks from boot to the process's start
            ticks = int((cs2procs.PROC / pid / "stat").read_text().rsplit(")", 1)[1].split()[19])
            up = float((cs2procs.PROC / "uptime").read_text().split()[0])
        except (OSError, ValueError, IndexError):
            continue
        return time.time() - up + ticks / os.sysconf("SC_CLK_TCK")
    return None


class Menu:
    """One join's look at CS2's menu (GSI) and the drill server's console."""

    def __init__(self) -> None:
        now, up = time.time(), started_at()
        self.fresh = up is None or now - up < JUST_S  # not up yet, or only just
        self.since = up if self.fresh and up is not None else now  # older posts are another CS2's
        self.first: float | None = None  # the first menu post seen
        self.end: float | None = None    # no link after this
        self.held = 0.0
        try:
            self.read = peekserver.console_log().stat().st_size  # older connects are not this join's
        except OSError:
            self.read = 0

    def _post(self) -> dict:
        """The newest GSI post if it is this CS2's and fresh, else {}."""
        try:
            p = json.loads(dmqueue.LAST.read_text())
            return p if p["t"] >= self.since and time.time() - p["t"] <= dmqueue.GSI_FRESH else {}
        except (OSError, ValueError, KeyError, TypeError):
            return {}

    def at_menu(self) -> bool:
        p = self._post()
        if not p or p.get("map"):
            return False
        self.first = self.first or p["t"]
        return True

    def on_map(self) -> bool:
        """A map after the menu: he is loading or in."""
        return self.first is not None and bool(self._post().get("map"))

    def connecting(self) -> bool:
        """The server saw a client connect less than HOLD_S ago."""
        try:
            with peekserver.console_log().open("rb") as f:
                if f.seek(0, 2) < self.read:
                    self.read = 0  # a new server's log
                f.seek(self.read)
                new = f.read()
        except OSError:
            new = b""
        new = new[:new.rfind(b"\n") + 1]  # whole lines; the rest next time
        self.read += len(new)
        if startsaw.server(new.decode(errors="replace"))["server_saw"] == "connecting":
            self.held = time.time() + HOLD_S
            log.info("the server sees a client connecting: no join link for %.0f s", HOLD_S)
        return time.time() < self.held

    def first_link(self, window: float | None, delay: float) -> bool:
        """Whether the first link goes now; `window`: when CS2's window was found. A CS2 long up
        gets it `delay` after its window, as before."""
        now = time.time()
        if not self.fresh:
            return window is not None and now - window >= delay
        if self.at_menu() and now - self.first >= MENU_DELAY:
            return True
        return window is not None and now - window >= MENU_WAIT_S

    def _due(self, sent: float, slow: float) -> bool:
        """The link sent at `sent` is to be sent again: `slow` s later, sooner at the menu."""
        if self.connecting():
            return False
        at = sent + slow
        if self.at_menu():  # a link sent before CS2 said menu (no post yet) goes again at once
            at = self.first + MENU_DELAY if self.fresh and sent < self.first else sent + RESEND_S
        return time.time() >= at

    def wait(self, joined: Callable[[], bool], slow: float) -> bool:
        """After a link: True when the next one is due, False when no more are to go."""
        sent = time.time()
        self.end = self.end or sent + SPAN_S
        while not joined():
            if self.on_map():
                log.warning("CS2 shows a map: no more joins")
                return False
            due = self._due(sent, slow)
            if time.time() >= self.end:
                log.warning("no player on the server after the joins")
                return False
            if due:
                return True
            time.sleep(POLL_S)
        return False
