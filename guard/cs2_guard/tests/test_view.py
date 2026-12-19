# Copyright (c) 2026 Krzysztof Rudnicki. MIT License.
"""The real widgets on the private xvfb display (never the live one)."""
from __future__ import annotations

import tkinter as tk

from cs2_guard._lock_view import (
    CREDIT_MARGIN,
    build_lock,
    fill_vars,
    install_credit,
    install_demo_close,
    make_vars,
    say,
)
from cs2_guard._verdict import decide
from cs2_guard.tests.conftest import NOON


def test_every_row_has_a_play_button_that_starts_its_drill() -> None:
    root = tk.Tk()
    try:
        shared = make_vars(root)
        fill_vars(shared, decide(NOON))
        pressed: list[str] = []
        items = [{"drill": "strafe", "name": "Strafe", "minutes": 10, "done": True},
                 {"drill": "dm", "name": "DM", "minutes": 10, "done": False}]
        column = build_lock(root, shared, items, pressed.append, week="Drill week")
        rows = [w for w in column.winfo_children() if str(w).split(".")[-1].startswith("row_")]
        assert [str(r).split("row_")[-1] for r in rows] == ["strafe", "dm", "match"]
        for r in rows:
            for b in r.winfo_children():
                if isinstance(b, tk.Button):
                    b.invoke()
        assert pressed == ["dm", "match"]
        assert shared.minutes.get() == "0 / 40 min"
        say(shared, "no", error=True)
        assert column.nametowidget("status").cget("fg") != column.nametowidget("minutes").cget("fg")
    finally:
        root.destroy()


def test_a_drill_played_in_full_has_no_play_button() -> None:
    root = tk.Tk()
    try:
        shared = make_vars(root)
        fill_vars(shared, decide(NOON))
        items = [{"drill": "peeks", "name": "Peeks", "minutes": 0, "played": 90, "full": 90,
                  "done": False, "drilled": True}]
        column = build_lock(root, shared, items, lambda _d: None, games_first=True)
        row = column.nametowidget("row_peeks")
        assert not [b for b in row.winfo_children() if isinstance(b, tk.Button)]
        texts = [w.cget("text") for w in row.winfo_children() if isinstance(w, tk.Label)]
        assert "  90 / 90 min played" in texts
        assert any(isinstance(b, tk.Button) for b in column.nametowidget("row_match").winfo_children())
    finally:
        root.destroy()


def test_the_demo_close_button_and_the_credit_sit_in_the_corners() -> None:
    root = tk.Tk()
    try:
        closed: list[int] = []
        install_demo_close(root, lambda: closed.append(1))
        button = root.nametowidget("close")
        assert button.cget("text") == "✕"
        assert button.place_info()["anchor"] == "ne"
        button.invoke()
        assert closed == [1]
        credit = install_credit(root)
        info = credit.place_info()
        assert info["anchor"] == "se" and info["x"] == str(-CREDIT_MARGIN)
    finally:
        root.destroy()
