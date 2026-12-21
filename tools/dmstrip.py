"""A corner strip with his DM moving share, for any DM session however it was started (kuhy,
2026-12-21: "I do not see on screen moving first shots N % line", the lock's strip only runs under
the guard's play phase). Read-only: it polls `coach.practice --live` and draws the guard's strip
(one line at the lower middle of DP-1, his main screen, over CS2). Ends when no DM session runs.
Run: python3 tools/dmstrip.py
"""
from __future__ import annotations

import json
import subprocess
import sys
import tkinter as tk
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
POLL_MS = 2000
Y_FRAC = 0.70  # of DP-1's height: above CS2's "Invulnerability cancelled" memo (lower middle), kuhy 2026-12-21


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


def one(ls: tuple[str, ...]) -> str:
    """The strip's lines as ONE short sentence (CLAUDE.md: one sentence on the screen)."""
    last = ls[1].split(" moving")[0].replace("last ", "last ") if len(ls) > 1 else ""
    head = ls[0].replace("Moving first shots", "Moving").split(" (")[0]
    return f"{head} · {last}" if last else head


def main() -> None:  # pragma: no cover - his desktop
    """One small line at the lower middle of his main screen (DP-1), over CS2: no focus, no input
    (override-redirect), the pointer and keys stay in the game."""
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
        ls = lines(poll())
        misses[0] = 0 if ls else misses[0] + 1
        if misses[0] >= 5:  # no DM session for ~10 s: done
            root.destroy()
            return
        if ls:
            label.configure(text=one(ls))
            place()
        root.after(POLL_MS, tick)

    root.after(0, tick)
    root.mainloop()


if __name__ == "__main__":  # pragma: no cover
    main()
