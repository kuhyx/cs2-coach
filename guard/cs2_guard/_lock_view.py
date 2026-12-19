# Copyright (c) 2026 Krzysztof Rudnicki. MIT License.
"""The lock window's widgets: rendering only, palette from gatelock.

One column per output: the day's minutes over a bar, then today's drills from
the coach (each with its own green ▶), a Premier match row, and one status
line (what is starting, or why the coach said no).
"""

from __future__ import annotations

from dataclasses import dataclass
import tkinter as tk
from typing import TYPE_CHECKING, Final

from gatelock import ButtonStyle, LockConfig, make_button
from kuhy_credit.tk import KuhyCredit

from cs2_guard._constants import MATCH

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from cs2_guard._verdict import Verdict

_CONFIG: Final = LockConfig()
_PALETTE: Final = _CONFIG.palette
_FONT: Final = _CONFIG.typography.font_family
CREDIT_MARGIN: Final = 16
BAR_WIDTH: Final = 640
BAR_HEIGHT: Final = 16
PLAY: Final = "▶"
DONE: Final = "✓"
MATCH_ROW: Final = {"drill": MATCH, "name": "Premier match", "minutes": 0, "done": False}
HINT: Final = (
    "Minutes count while you play the drill map. Alt-tab, idle or quit"
    " and the lock comes back."
)


@dataclass
class SharedVars:
    """Tk variables mastered on the root, so every monitor shows one state."""

    minutes: tk.StringVar
    fraction: tk.DoubleVar
    status: tk.StringVar
    error: tk.BooleanVar


def make_vars(root: tk.Misc) -> SharedVars:
    """Create the shared variables once."""
    return SharedVars(
        minutes=tk.StringVar(master=root),
        fraction=tk.DoubleVar(master=root),
        status=tk.StringVar(master=root),
        error=tk.BooleanVar(master=root),
    )


def fill_vars(shared: SharedVars, verdict: Verdict) -> None:
    """Show ``verdict``'s numbers."""
    bank = f"  (+{verdict.banked} banked)" if verdict.banked else ""
    # game minutes apart: drills never pay them (kuhy, 2026-12-18: "a + b please")
    games = (f"\nGames {verdict.games} / {verdict.games_ask} min: play a ranked match"
             " (Premier, Competitive or Wingman)") if verdict.games_ask else ""
    shared.minutes.set(f"{verdict.minutes} / {verdict.quota} min{bank}{games}")
    shared.fraction.set(min(verdict.paid / max(verdict.quota, 1), 1.0))


def say(shared: SharedVars, text: str, *, error: bool = False) -> None:
    """The one status line: plain, or red for a refusal."""
    shared.error.set(error)
    shared.status.set(text)


def _row(
    parent: tk.Misc,
    item: dict[str, object],
    on_start: Callable[[str], None],
    *,
    primary: bool,
) -> None:
    drill = str(item["drill"])
    row = tk.Frame(parent, bg=_PALETTE.bg, name=f"row_{drill}")
    row.pack(anchor="w", fill="x", pady=4)
    # a drill played in full gets no ▶ (kuhy, 2026-12-19: "if I am done with peeks why the hell
    # does the lock show me the option to play them"): only a ranked match pays what is left
    played = bool(item.get("drilled") or item.get("done"))
    if not played:
        style = ButtonStyle(variant="primary" if primary else "secondary")
        button = make_button(row, _CONFIG, PLAY, lambda: on_start(drill), style)
        button.pack(side="left", padx=(0, 16))
    done = played
    tk.Label(
        row, text=str(item.get("name") or drill), bg=_PALETTE.bg,
        fg=_PALETTE.muted if done else _PALETTE.fg, font=(_FONT, 18),
    ).pack(side="left")
    minutes = int(item.get("minutes") or 0)
    full = int(item.get("full") or 0)
    extra = (f"  {full} / {full} min played" if played and full else f"  {minutes} min" if minutes
             else "  played" if played else "  counts the whole match")
    tk.Label(row, text=extra, bg=_PALETTE.bg, fg=_PALETTE.muted, font=(_FONT, 14)).pack(
        side="left"
    )
    if done:
        tk.Label(row, text=f"  {DONE}", bg=_PALETTE.bg, fg=_PALETTE.success,
                 font=(_FONT, 18, "bold")).pack(side="left")


def build_lock(
    parent: tk.Misc,
    shared: SharedVars,
    items: Sequence[dict[str, object]],
    on_start: Callable[[str], None],
    *,
    week: str = "",
    games_first: bool = False,
) -> tk.Frame:
    """The column every output shows; ``games_first``: game minutes owed, the match ▶ leads."""
    parent.configure({"bg": _PALETTE.bg})
    column = tk.Frame(parent, bg=_PALETTE.bg)
    column.place(relx=0.5, rely=0.5, anchor="center")
    title = "CS2 practice" + (f" · {week}" if week else "")
    tk.Label(column, text=title, bg=_PALETTE.bg, fg=_PALETTE.accent,
             font=(_FONT, 32, "bold"), name="title").pack(anchor="w", pady=(0, 16))
    tk.Label(column, textvariable=shared.minutes, bg=_PALETTE.bg, fg=_PALETTE.fg,
             font=(_FONT, 20), name="minutes").pack(anchor="w", pady=(0, 8))
    gauge = tk.Canvas(column, name="bar", width=BAR_WIDTH, height=BAR_HEIGHT,
                      bg=_PALETTE.field_bg, highlightthickness=0)
    gauge.pack(anchor="w", pady=(0, 24))
    _draw_bar(gauge, shared.fraction)
    shared.fraction.trace_add("write", lambda *_a: _draw_bar(gauge, shared.fraction))
    first = MATCH_ROW if games_first else next(
        (i for i in items if not (i.get("done") or i.get("drilled"))), None)
    for item in [*items, MATCH_ROW]:
        _row(column, item, on_start, primary=item is first or (first is None and item is MATCH_ROW))
    tk.Label(column, text=HINT, bg=_PALETTE.bg, fg=_PALETTE.muted, font=(_FONT, 12),
             wraplength=BAR_WIDTH, justify="left").pack(anchor="w", pady=(24, 8))
    status = tk.Label(column, textvariable=shared.status, bg=_PALETTE.bg, fg=_PALETTE.fg,
                      font=(_FONT, 16), wraplength=BAR_WIDTH, justify="left", name="status")
    status.pack(anchor="w")

    def recolour(*_a: object) -> None:
        status.configure(fg=_PALETTE.danger if shared.error.get() else _PALETTE.fg)

    shared.error.trace_add("write", recolour)
    recolour()
    return column


def _draw_bar(gauge: tk.Canvas, fraction: tk.DoubleVar) -> None:
    gauge.delete("fill")
    width = int(BAR_WIDTH * fraction.get())
    gauge.create_rectangle(0, 0, width, BAR_HEIGHT, fill=_PALETTE.accent, width=0, tags="fill")


def install_demo_close(parent: tk.Misc, on_close: Callable[[], None]) -> None:
    """A close button so a demo can never trap the developer."""
    tk.Button(parent, name="close", text="✕", command=on_close).place(
        relx=0.98, rely=0.02, anchor="ne"
    )


def install_credit(parent: tk.Misc) -> KuhyCredit:
    """The shared kuhy logo in the bottom-right corner of one output."""
    credit = KuhyCredit(parent)
    credit.place(relx=1.0, rely=1.0, x=-CREDIT_MARGIN, y=-CREDIT_MARGIN, anchor="se")
    return credit
