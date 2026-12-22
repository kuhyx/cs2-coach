"""The monitor a session's video records (scripts/record_match.sh): his game monitor, DP-1, only.

Review 1797840757: the DM video held the whole X screen, DP-1 (3840x2160 at 0,0) and HDMI-1
(2560x1440 at 3840,0) side by side, scaled into 1920x1080 with black bars, so the game was about
576x324 of each 960x540 review still and his crosshair and the enemy's head could not be judged.
The script's own pick fell back to the whole screen ("screen") whenever CS2's window was not found
where it looked: `xdotool search --class cs2` is an unanchored regex that also finds the coach's
"cs2-coach" windows. So GAME is taken whenever xrandr lists it; else the monitor CS2's game window
(exact class "cs2", as coach.cs2ctl) is on, the primary one, the first one, and "screen" only when
xrandr lists none. CS2COACH_GAME_MONITOR names another game monitor.

Run by the script as a plain file with the system python3 (stdlib only, no coach import).
"""
from __future__ import annotations

import os
import re
import subprocess

GAME = "DP-1"   # kuhy's main screen, where CS2 runs (tools/dmstrip.py draws on it too)
WHOLE = "screen"  # gpu-screen-recorder's every monitor at once
# " 0: +*DP-1 3840/600x2160/340+0+0  DP-1": width, x, primary, name
_LINE = re.compile(r"^\s*\d+:\s+\+?(\*?)\S+\s+(\d+)/\d+x\d+/\d+\+(-?\d+)\+-?\d+\s+(\S+)\s*$")


def monitors(listing: str) -> list[tuple[str, int, int, bool]]:
    """(name, x, width, primary) of each monitor in `xrandr --listactivemonitors` output."""
    out = []
    for line in listing.splitlines():
        if m := _LINE.match(line):
            out.append((m[4], int(m[3]), int(m[2]), bool(m[1])))
    return out


def pick(listing: str, cs2_x: int | None = None, game: str = GAME) -> str:
    """The monitor to record: `game` when listed, else the one holding x `cs2_x`, the primary, the first."""
    mons = monitors(listing)
    if not mons:
        return WHOLE
    by_name = [m[0] for m in mons]
    if game in by_name:
        return game
    if cs2_x is not None:
        for name, x, w, _ in mons:
            if x <= cs2_x < x + w:
                return name
    return next((m[0] for m in mons if m[3]), by_name[0])


def _run(*cmd: str) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=10, check=False).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def cs2_x() -> int | None:
    """The left edge of CS2's visible game window, or None."""
    win = _run("xdotool", "search", "--onlyvisible", "--classname", "^cs2$").split()
    if not win:
        return None
    geo = dict(ln.split("=", 1) for ln in _run("xdotool", "getwindowgeometry", "--shell", win[-1]).splitlines()
               if "=" in ln)
    try:
        return int(geo["X"])
    except (KeyError, ValueError):
        return None


def main() -> str:
    listing = _run("xrandr", "--listactivemonitors")
    game = os.environ.get("CS2COACH_GAME_MONITOR") or GAME
    return pick(listing, None if game in [m[0] for m in monitors(listing)] else cs2_x(), game)


if __name__ == "__main__":
    print(main())
