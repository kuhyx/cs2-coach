"""The strip over CS2 with his DM first shots (kuhy, 2026-12-21: "I do not see on screen moving first
shots N % line", "it should appear within 100 ms of me shooting"): one line at the lower middle of DP-1,
his main screen: the moving share of his last 5 first shots and how the last one was taken. Shots come
from his keys and clicks as they happen (coach.inputlive, coach.dmlast.Live); `coach.practice --live`,
every 2 s on a thread, says only whether a DM session is on its map and gives the first line. Ends when
no DM session runs.
Run: python3 tools/dmstrip.py
"""
from __future__ import annotations

import fcntl
import json
import subprocess
import sys
import threading
import time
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


def gate(live: dict | None) -> bool:
    """A DM session is on its map now: his clicks are shots (not the menu's)."""
    return bool(live and live.get("drill") == "dm" and (live.get("evidence") or {}).get("on_map"))


def follow(st: dict, stop: threading.Event) -> None:
    """The coach's word every 2 s (a thread: it never holds up the strip): is a DM session on, and the
    sentence for the shots it already has. Five misses in a row end the strip."""
    while not stop.is_set():
        live = poll()
        st["seed"], st["on"] = sentence(live), gate(live)
        st["misses"] = 0 if st["seed"] else st["misses"] + 1
        stop.wait(POLL_MS / 1000)


def listen(st: dict) -> None:  # pragma: no cover - his X server
    """His keys and clicks as they happen (coach.inputlive): a first shot sets the text at once."""
    from coach import dmqueue, inputlive
    live, read = dmlast.Live(), 0.0
    for ev in inputlive.stream():
        if time.time() - read > 0.25:  # his gun and health, as the game last posted them
            read = time.time()
            live.context(*dmqueue.gun_hp())
        text = live.feed(*ev)
        if not st["on"]:
            live.shots.clear()  # the menu's clicks are no shots
        elif text:
            st["text"] = text


def main() -> None:  # pragma: no cover - his desktop
    """One small line at the lower middle of his main screen (DP-1), over CS2: no focus, no input
    (override-redirect), the pointer and keys stay in the game. A shot shows within ~20 ms."""
    lock = (ROOT / "data" / "dmstrip.lock").open("a")  # one strip at a time: practice.start launches one per DM session
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return
    st: dict = {"seed": None, "on": False, "misses": 0, "text": None}
    stop = threading.Event()
    threading.Thread(target=follow, args=(st, stop), daemon=True).start()
    threading.Thread(target=listen, args=(st,), daemon=True).start()
    root = tk.Tk()
    root.withdraw()
    win = tk.Toplevel(root)
    win.overrideredirect(True)
    win.attributes("-topmost", True)
    win.configure(bg="#111111")
    label = tk.Label(win, text="", fg="#e0a030", bg="#111111", font=("sans", 22, "bold"), padx=18, pady=4)
    label.pack()
    shown = [""]

    def tick() -> None:
        if st["misses"] >= 5:  # no DM session for ~10 s: done
            stop.set()
            root.destroy()
            return
        if text := st["text"] or st["seed"]:
            if text != shown[0]:
                shown[0] = text
                label.configure(text=text)
                win.update_idletasks()
                win.geometry(f"+{(3840 - win.winfo_reqwidth()) // 2}+{round(2160 * Y_FRAC) - win.winfo_reqheight()}")  # DP-1: 3840x2160 at 0,0
                win.lift()
        root.after(10, tick)

    root.after(0, tick)
    root.mainloop()


if __name__ == "__main__":  # pragma: no cover
    main()
