# Copyright (c) 2027 Krzysztof Rudnicki. MIT License.
"""The lock and the strip as windows in Flutter.

The rules stay in ``_lock`` and ``_strip``; ``packages/cs2_guard_gate`` only
draws, in a program of its own. Without that program, or when it dies, the same
windows come up in Tk (:class:`Windows`).
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
import time
from typing import TYPE_CHECKING, Any, Final, Protocol

from gatelock import assert_not_under_pytest
from gatelock.flutter_window import CLOSED, FlutterWindow, WindowDiedError

from cs2_guard._lock import LockRules, Outcome
from cs2_guard._lock_view import fraction, minutes_text, open_rows, title_text

if TYPE_CHECKING:
    from collections.abc import Callable

    from gatelock.corner_strip import StripContent

    from cs2_guard._focus import Rect
    from cs2_guard._verdict import Verdict

_logger: Final = logging.getLogger(__name__)
PROGRAM: Final = Path.home() / ".local/lib/cs2-guard/cs2_guard_gate"
"""``scripts/build_window.sh`` puts it there, ``scripts/pc_side.sh`` takes it away."""
START_SECONDS: Final = 30.0
TICK: Final = 0.25
_SIGNS: Final = "⚠✗ "
"""The window has an icon for a problem."""


class Corner(Protocol):
    """A strip in the corner, in Tk or in Flutter."""

    def show(self, text: StripContent | None, cs2: Rect | None = None) -> None:
        """Say ``text`` where CS2 is not; None hides it."""


class _Window(FlutterWindow):
    """A window that has to say something soon, or it counts as dead.

    It also does when it closes unasked: then nothing holds the screen.
    """

    def __init__(self, *arguments: str) -> None:
        super().__init__([str(PROGRAM), *arguments])
        self._limit: float | None = time.monotonic() + START_SECONDS

    def _listen(self) -> None:
        super()._listen()
        self._program.stdout.close()  # the program ended; the gate goes on for hours

    def wait(self, seconds: float) -> dict[str, Any] | None:
        said = super().wait(seconds)
        if said is not None:
            self._limit = None
            if said["event"] == CLOSED:
                msg = "the window closed by itself"
                raise WindowDiedError(msg)
        elif self._limit is not None and time.monotonic() > self._limit:
            msg = "the window does not come up"
            raise WindowDiedError(msg)
        return said


class Windows:
    """Flutter as long as it works, else Tk, for the life of this process."""

    def __init__(self) -> None:
        """Nothing went wrong yet."""
        self.broken = False

    def show[T](self, flutter: Callable[[], T], tk: Callable[[], T]) -> T:
        """The answer of the one that works."""
        if not self.broken and os.access(PROGRAM, os.X_OK):
            try:
                return flutter()
            except WindowDiedError:
                _logger.exception("no window in Flutter any more: Tk takes over")
                self.broken = True
        return tk()


WINDOWS: Final = Windows()


class FlutterLock(LockRules):
    """The lock; :meth:`run` blocks until it releases.

    The window holds the claim and the grab, and steps back for a higher lock
    by itself, so there is no ``"yield"`` here.
    """

    def __init__(self, verdict: Verdict, plan: dict[str, object], *, production: bool) -> None:
        """Nothing is on the screen before :meth:`run`."""
        assert_not_under_pytest("the cs2-guard lock")
        super().__init__(verdict, plan)
        self._arguments = [] if production else ["--demo"]
        self._failure = ""
        rows, main = open_rows(self._items, games_first=self._games_first)
        self._state: dict[str, object] = {
            "title": title_text(self._week),
            "rows": [
                [str(r["drill"]), str(r.get("name") or r["drill"]),
                 f"{r['minutes']} min" if r.get("minutes") else ""]
                for r in rows
            ],
            "main": str(main["drill"]),
            "status": "",
            "error": False,
        }
        self._fill(verdict)
        if plan.get("error"):
            self._say(f"Coach: {plan['error']}. Ranked still works.", error=True)

    def _say(self, text: str, *, error: bool = False) -> None:
        self._state |= {"status": text.lstrip(_SIGNS) if error else text, "error": error}

    def _fill(self, verdict: Verdict) -> None:
        self._state |= {"minutes": minutes_text(verdict).split("\n"), "fraction": fraction(verdict)}

    def _take(self, event: dict[str, Any]) -> None:
        """One turn. A failure never ends the lock; the log gets it once, not four times a second."""
        try:
            if event["event"] == "press":
                self.press(event["id"])
            elif event["event"] == "close" and self._arguments:
                self._finish(Outcome("closed"))
            self._turn(int(TICK * 1000))
        except Exception as exc:
            if repr(exc) != self._failure:
                self._failure = repr(exc)
                _logger.exception("a turn of the lock failed")

    def run(self) -> Outcome:
        """Hold the screen until the lock lets go; say why."""
        try:
            window = _Window("lock", *self._arguments)
            try:
                while not self._closed:
                    window.show(self._state)
                    self._take(window.wait(TICK) or {"event": ""})
            finally:
                window.close()
        finally:
            self._watcher.close()
        return self.outcome


class _Strip:
    """One program for the whole phase; it hides itself when there is nothing to say."""

    def __init__(self, window: _Window) -> None:
        self._window = window

    def show(self, text: StripContent | None, cs2: Rect | None = None) -> None:
        """Say ``text`` where CS2 is not; None hides it."""
        said = ("", ()) if text is None else (text.title, text.lines)
        self._window.show({
            "shown": text is not None, "title": said[0], "lines": list(said[1]),
            "cs2": None if cs2 is None else list(cs2),
        })


def hold(turn: Callable[[Corner], bool], pause: float) -> None:
    """Run ``turn`` with a strip every ``pause`` seconds until it says False."""
    window = _Window("strip")
    strip = _Strip(window)
    try:
        strip.show(None)
        while turn(strip):
            window.wait(pause)
    finally:
        window.close()
