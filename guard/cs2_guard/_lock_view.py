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
MATCH_ROW: Final = {"drill": MATCH, "name": "Ranked", "minutes": 0, "done": False}
HINT: Final = "🎮 → ⏱ · Alt-Tab → 🔒"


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


def minutes_text(verdict: Verdict) -> str:
    """The minutes of the day, and under them those of games."""
    bank = f"  (+{verdict.banked} banked)" if verdict.banked else ""
    # game minutes apart: drills never pay them (kuhy, 2026-12-18: "a + b please")
    games = f"\nRanked: {verdict.games} / {verdict.games_ask} min" if verdict.games_ask else ""
    return f"{verdict.minutes} / {verdict.quota} min{bank}{games}"


def fraction(verdict: Verdict) -> float:
    """How full the bar is."""
    return min(verdict.paid / max(verdict.quota, 1), 1.0)


def fill_vars(shared: SharedVars, verdict: Verdict) -> None:
    """Show ``verdict``'s numbers."""
    shared.minutes.set(minutes_text(verdict))
    shared.fraction.set(fraction(verdict))


def title_text(week: str) -> str:
    """The heading, with the week of the plan."""
    return "CS2 practice" + (f" · {week}" if week else "")


def open_rows(
    items: Sequence[dict[str, object]], *, games_first: bool
) -> tuple[list[dict[str, object]], dict[str, object]]:
    """The rows of the lock, and the one with the main button.

    A drill played in full is not shown at all (kuhy, 2026-12-19: "why the hell do you show me
    an option to play those drills in the first place if they are finished, just do not render
    the line"): only what can still pay the lock is on it.
    """
    left = [i for i in items if not (i.get("done") or i.get("drilled"))]
    return [*left, MATCH_ROW], MATCH_ROW if games_first else next(iter(left), MATCH_ROW)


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
    style = ButtonStyle(variant="primary" if primary else "secondary")
    button = make_button(row, _CONFIG, PLAY, lambda: on_start(drill), style)
    button.pack(side="left", padx=(0, 16))
    tk.Label(
        row, text=str(item.get("name") or drill), bg=_PALETTE.bg, fg=_PALETTE.fg, font=(_FONT, 18),
    ).pack(side="left")
    minutes = int(item.get("minutes") or 0)
    extra = f"  {minutes} min" if minutes else "  🏁"
    tk.Label(row, text=extra, bg=_PALETTE.bg, fg=_PALETTE.muted, font=(_FONT, 14)).pack(
        side="left"
    )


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
    tk.Label(column, text=title_text(week), bg=_PALETTE.bg, fg=_PALETTE.accent,
             font=(_FONT, 32, "bold"), name="title").pack(anchor="w", pady=(0, 16))
    tk.Label(column, textvariable=shared.minutes, bg=_PALETTE.bg, fg=_PALETTE.fg,
             font=(_FONT, 20), justify="left", name="minutes").pack(anchor="w", pady=(0, 8))
    gauge = tk.Canvas(column, name="bar", width=BAR_WIDTH, height=BAR_HEIGHT,
                      bg=_PALETTE.field_bg, highlightthickness=0)
    gauge.pack(anchor="w", pady=(0, 24))
    _draw_bar(gauge, shared.fraction)
    shared.fraction.trace_add("write", lambda *_a: _draw_bar(gauge, shared.fraction))
    rows, first = open_rows(items, games_first=games_first)
    for item in rows:
        _row(column, item, on_start, primary=item is first)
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
    # 44 px or more, Return like every button, and a ring where the keyboard is
    button = tk.Button(
        parent, name="close", text="✕", command=on_close, padx=18, pady=14,
        highlightthickness=3, highlightcolor=_PALETTE.accent,
    )
    button.bind("<Return>", lambda _event: on_close())
    button.place(relx=0.98, rely=0.02, anchor="ne")


def install_credit(parent: tk.Misc) -> KuhyCredit:
    """The shared kuhy logo in the bottom-right corner of one output."""
    credit = KuhyCredit(parent)
    credit.place(relx=1.0, rely=1.0, x=-CREDIT_MARGIN, y=-CREDIT_MARGIN, anchor="se")
    return credit
