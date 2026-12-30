"""The DM strip's window (tools/dmstrip.py): one fixed size, so its text is never cut (review 1798460611: at the
moment of a shot it read "2 stopped, 1/" with both ends gone). The window was as wide as its text, and Tk drew
the new text before it had resized and moved it.

The width is that of the longest shot line or fault cue in the strip's font, measured once: a new line only
changes the text and colour. A wider one ("Waiting for your first shots", before his first shot) gets its size
and position before its text, and a later narrower one its text before the size. No focus, no input
(override-redirect), on top: the pointer and keys stay in the game.
Light imports only: the strip runs on the system Python.
"""
from __future__ import annotations

import tkinter as tk

from coach import dmfault, dmlast

SCREEN = (3840, 2160)  # DP-1, his main screen, at 0,0
BG = "#111111"


def usual() -> list[str]:
    """The widest form of each shot line and fault cue."""
    shots = [dmlast.say({"last": {"class": c, "speed": 250}, "moving_pct": 100, "n": 5}, rule)
             for c, rule in (("moving", "tap"), ("counter", "tap"), ("still", "tap"), ("release", "tap"), ("release", "hs"))]
    cues = (*dmfault.CUES.values(), *dmfault.TAP.values(), dmfault.WAIT)
    return shots + [c.format(n=dmfault.N, of=dmfault.N) for c in cues]


class Strip:
    """`win`: the strip's window, its bottom edge at `y_frac` of the screen's height."""

    def __init__(self, root: tk.Tk, font_pt: int, y_frac: float) -> None:
        self.win = tk.Toplevel(root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.configure(bg=BG)
        look = {"font": ("sans", font_pt, "bold"), "padx": 36, "pady": 4}
        self.label = tk.Label(self.win, text="", bg=BG, **look)
        self.label.pack(expand=True, fill="both")
        self.ruler = tk.Label(self.win, **look)  # never packed: it only measures
        self.bottom = round(SCREEN[1] * y_frac)
        sizes = [self.measure(t) for t in usual()]
        self.fixed = (max(w for w, _ in sizes), max(h for _, h in sizes))
        self.size = (0, 0)  # none set yet: until the first line the window is Tk's own

    def measure(self, text: str) -> tuple[int, int]:
        self.ruler.configure(text=text)
        return self.ruler.winfo_reqwidth(), self.ruler.winfo_reqheight()

    def place(self, size: tuple[int, int]) -> None:
        self.size = size
        self.win.geometry(f"{size[0]}x{size[1]}+{(SCREEN[0] - size[0]) // 2}+{self.bottom - size[1]}")
        self.win.update_idletasks()

    def show(self, text: str, fg: str) -> None:
        """`text` in `fg`; the window is never narrower than the text in it."""
        size = tuple(map(max, self.fixed, self.measure(text)))
        grows = size[0] > self.size[0] or size[1] > self.size[1]
        if grows:
            self.place(size)
        self.label.configure(text=text, fg=fg)
        if not grows and size != self.size:
            self.win.update_idletasks()  # the narrower text is drawn before the window shrinks
            self.place(size)
        self.win.lift()
