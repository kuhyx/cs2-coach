"""coach/dmwindow.py: the DM strip's window keeps one width, so its text is never cut. Fake Tk: no display."""
from __future__ import annotations

import pytest

from coach import dmfault, dmwindow

LONG = "Waiting for your first shots, and then some more of them"


class Win:
    def __init__(self, calls: list) -> None:
        self.calls, self.width = calls, None

    def overrideredirect(self, on: bool) -> None:
        self.calls.append(("override", on))

    def attributes(self, *args) -> None:
        self.calls.append(("attributes", *args))

    def configure(self, **kw) -> None:
        pass

    def geometry(self, spec: str) -> None:
        self.width = int(spec.split("x")[0])
        self.calls.append(("geometry", spec))

    def update_idletasks(self) -> None:
        self.calls.append(("update",))

    def lift(self) -> None:
        self.calls.append(("lift",))


class Label:
    """10 px a character. The packed one fails when text goes into a window too narrow for it."""

    def __init__(self, win: Win, text: str = "", **kw) -> None:
        self.win, self.text, self.packed = win, text, False

    def pack(self, **kw) -> None:
        self.packed = True

    def configure(self, text: str, fg: str = "") -> None:
        self.text = text
        if self.packed:
            assert self.win.width >= self.winfo_reqwidth(), f"cut: {text!r}"
            self.win.calls.append(("text", text, fg))

    def winfo_reqwidth(self) -> int:
        return 10 * len(self.text)

    def winfo_reqheight(self) -> int:
        return 142


@pytest.fixture
def strip(monkeypatch: pytest.MonkeyPatch) -> dmwindow.Strip:
    calls: list = []
    monkeypatch.setattr(dmwindow.tk, "Toplevel", lambda root: Win(calls))
    monkeypatch.setattr(dmwindow.tk, "Label", Label)
    return dmwindow.Strip(None, 72, 0.74)


def test_usual_holds_every_shot_word_and_fault_cue() -> None:
    lines = dmwindow.usual()
    for word in ("250 moving, 5/5", "250 counter, 5/5", "250 still, 5/5", "250 let go, 5/5", "250 stopped, 5/5"):
        assert word in lines
    of = dmfault.N
    for cue in (*dmfault.CUES.values(), *dmfault.TAP.values(), dmfault.WAIT):
        assert cue.format(n=of, of=of) in lines


def test_the_width_is_the_longest_usual_line_and_nothing_is_placed_before_a_line(strip) -> None:
    assert strip.fixed == (10 * max(map(len, dmwindow.usual())), 142)
    assert not [c for c in strip.win.calls if c[0] == "geometry"]


def test_a_usual_line_after_the_first_changes_only_the_text(strip) -> None:
    w, h = strip.fixed
    strip.show("moving, 1/5", "red")
    spec = f"{w}x{h}+{(3840 - w) // 2}+{round(2160 * 0.74) - h}"
    assert [c for c in strip.win.calls if c[0] == "geometry"] == [("geometry", spec)]
    strip.win.calls.clear()
    for text in ("9 stopped, 1/5", "0 counter, 0/5"):
        strip.show(text, "white")
    assert strip.win.calls == [("text", "9 stopped, 1/5", "white"), ("lift",), ("text", "0 counter, 0/5", "white"), ("lift",)]


def test_a_wider_line_gets_its_size_first_and_the_next_narrower_one_its_text_first(strip) -> None:
    strip.show("moving, 1/5", "red")
    strip.win.calls.clear()
    strip.show(LONG, "amber")
    assert [c[0] for c in strip.win.calls] == ["geometry", "update", "text", "lift"]
    assert strip.size[0] == 10 * len(LONG)
    strip.win.calls.clear()
    strip.show("moving, 1/5", "red")
    assert [c[0] for c in strip.win.calls] == ["text", "update", "geometry", "update", "lift"]
    assert strip.size == strip.fixed
