"""A corner strip with his DM moving share, for any DM session however it was started (kuhy,
2026-12-21: "I do not see on screen moving first shots N % line", the lock's strip only runs under
the guard's play phase). Read-only: it polls `coach.practice --live` and draws the guard's strip
(cs2_guard._strip._Strip: on an output CS2 does not cover, here HDMI-1). Ends when no DM session runs.
Run: PYTHONPATH=guard:/home/kuhy/src/utils/gatelock python3 tools/dmstrip.py
"""
from __future__ import annotations

import json
import subprocess
import sys
import tkinter as tk
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
POLL_MS = 2000


def lines(live: dict | None) -> tuple[str, ...] | None:
    """The strip's lines for a running DM session, None when there is none."""
    if not live or live.get("drill") != "dm":
        return None
    r = (live.get("evidence") or {}).get("rules") or {}
    if r.get("moving_pct") is None:
        return ("Moving first shots: waiting for your first shots",)
    recent = r.get("recent") or {}
    out = [f"Moving first shots {r['moving_pct']:.0f} % ({r.get('first_shots', 0)} shots)"]
    if recent:
        out.append(f"last {recent.get('n')}: {recent.get('moving_pct'):.0f} % moving, mid-strafe {recent.get('fault_n')}")
    return tuple(out)


def poll() -> dict | None:
    try:
        out = subprocess.run([str(ROOT / ".venv/bin/python"), "-m", "coach.practice", "--live"], cwd=ROOT,
                             capture_output=True, text=True, timeout=20, check=False).stdout
        d = json.loads(out)
        return d if isinstance(d, dict) else None
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None


def main() -> None:  # pragma: no cover - his desktop
    from gatelock.corner_strip import StripContent

    from cs2_guard._strip import _Strip
    root = tk.Tk()
    root.withdraw()
    strip, misses = _Strip(root), [0]

    def tick() -> None:
        ls = lines(poll())
        misses[0] = 0 if ls else misses[0] + 1
        if misses[0] >= 5:  # no DM session for ~10 s: done
            root.destroy()
            return
        if ls:
            strip.show(StripContent("CS2 · Deathmatch", ls))
        root.after(POLL_MS, tick)

    root.after(0, tick)
    root.mainloop()


if __name__ == "__main__":  # pragma: no cover
    main()
