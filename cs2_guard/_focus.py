# Copyright (c) 2026 Krzysztof Rudnicki. MIT License.
"""Is CS2 the window in front? (``xdotool``; None when it cannot tell)."""

from __future__ import annotations

import logging
import shutil
import subprocess
from typing import Final

_logger: Final = logging.getLogger(__name__)
CS2_CLASSES: Final = frozenset({"cs2", "counter-strike 2", "steam_app_730"})
_TIMEOUT_S: Final = 1.0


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
