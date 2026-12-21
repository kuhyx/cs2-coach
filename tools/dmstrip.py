"""A corner strip with his DM moving share, for any DM session however it was started (kuhy,
2026-12-21: "I do not see on screen moving first shots N % line", the lock's strip only runs under
the guard's play phase). Read-only: it polls `coach.practice --live` and draws the guard's strip
(one line, his last 5 first shots' moving share and how the last one was taken, at the lower middle of DP-1, his main screen, over CS2). Ends when no DM session runs.
Run: python3 tools/dmstrip.py
"""
from __future__ import annotations

import fcntl
import json
import subprocess
import sys
import tkinter as tk
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from coach import dmlast  # noqa: E402
POLL_MS = 2000
Y_FRAC = 0.74  # of DP-1's height: above CS2's "Invulnerability cancelled" memo (lower middle), kuhy 2026-12-21 (0.70, then "a little bit lower")


def sentence(live: dict | None) -> str | None:
    """The strip's one sentence for a running DM session ("Last 5: 40 % moving · last shot: moving A/D"),
    None when there is none (coach.dmlast)."""
    if not live or live.get("drill") != "dm":
        return None
    r = (live.get("evidence") or {}).get("rules") or {}
    return dmlast.say(r.get("last_shots")) or "Waiting for your first shots"


def poll() -> dict | None:
    try:
        out = subprocess.run([str(ROOT / ".venv/bin/python"), "-m", "coach.practice", "--live"], cwd=ROOT,
                             capture_output=True, text=True, timeout=20, check=False).stdout
        d = json.loads(out)
        return d if isinstance(d, dict) else None
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None


def main() -> None:  # pragma: no cover - his desktop
    """One small line at the lower middle of his main screen (DP-1), over CS2: no focus, no input
    (override-redirect), the pointer and keys stay in the game."""
    lock = (ROOT / "data" / "dmstrip.lock").open("a")  # one strip at a time: practice.start launches one per DM session
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return
    root = tk.Tk()
    root.withdraw()
    win = tk.Toplevel(root)
    win.overrideredirect(True)
    win.attributes("-topmost", True)
    win.configure(bg="#111111")
    label = tk.Label(win, text="", fg="#e0a030", bg="#111111", font=("sans", 22, "bold"), padx=18, pady=4)
    label.pack()
    misses = [0]

    def place() -> None:
        win.update_idletasks()
        win.geometry(f"+{(3840 - win.winfo_reqwidth()) // 2}+{round(2160 * Y_FRAC) - win.winfo_reqheight()}")  # DP-1: 3840x2160 at 0,0
        win.lift()

    def tick() -> None:
        text = sentence(poll())
        misses[0] = 0 if text else misses[0] + 1
        if misses[0] >= 5:  # no DM session for ~10 s: done
            root.destroy()
            return
        if text:
            label.configure(text=text)
            place()
        root.after(POLL_MS, tick)

    root.after(0, tick)
    root.mainloop()


if __name__ == "__main__":  # pragma: no cover
    main()
