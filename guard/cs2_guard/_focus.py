# Copyright (c) 2026 Krzysztof Rudnicki. MIT License.
"""Is CS2 the window in front, and where is it? (``xdotool``; None when it cannot tell)."""

from __future__ import annotations

import logging
import shutil
import subprocess
from typing import Final

_logger: Final = logging.getLogger(__name__)
CS2_CLASSES: Final = frozenset({"cs2", "counter-strike 2", "steam_app_730"})
_TIMEOUT_S: Final = 1.0
# xdotool matches --class as a case-insensitive extended regex; anchored so the
# coach's own window (class "cs2-coach") is not taken for the game.
_CLASS_RE: Final = "^(" + "|".join(sorted(CS2_CLASSES)) + ")$"
_GEOMETRY_KEYS: Final = ("X", "Y", "WIDTH", "HEIGHT")

Rect = tuple[int, int, int, int]


def cs2_focused() -> bool | None:
    """True/False for the focused window's class; None: no xdotool or no answer."""
    tool = shutil.which("xdotool")
    if tool is None:
        return None
    try:
        done = subprocess.run(
            [tool, "getactivewindow", "getwindowclassname"],
            capture_output=True, text=True, timeout=_TIMEOUT_S, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        _logger.warning("xdotool did not answer", exc_info=True)
        return None
    if done.returncode != 0:
        return None
    return done.stdout.strip().lower() in CS2_CLASSES


def cs2_rect() -> Rect | None:
    """(x, y, width, height) of the first visible CS2 window, else None.

    Visible means mapped: i3 unmaps windows on workspaces not shown, so CS2
    alt-tabbed away to a hidden workspace covers nothing.
    """
    tool = shutil.which("xdotool")
    if tool is None:
        return None
    try:
        done = subprocess.run(
            [tool, "search", "--onlyvisible", "--class", _CLASS_RE,
             "getwindowgeometry", "--shell", "%1"],
            capture_output=True, text=True, timeout=_TIMEOUT_S, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        _logger.warning("xdotool did not answer", exc_info=True)
        return None
    if done.returncode != 0:
        return None
    fields = dict(line.split("=", 1) for line in done.stdout.splitlines() if "=" in line)
    try:
        x, y, w, h = (int(fields[key]) for key in _GEOMETRY_KEYS)
    except (KeyError, ValueError):
        return None
    return (x, y, w, h)
