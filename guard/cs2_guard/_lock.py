# Copyright (c) 2026 Krzysztof Rudnicki. MIT License.
"""The lock: a gatelock consumer that lets go for a CS2 session or the quota.

It holds until one of:

* a ▶ press starts a coach session (``Outcome.kind == "play"``): the gate
  watches it with the corner strip and brings the lock back if it stalls;
* the coach asks for a desktop fix first (subscribe to a workshop map, its
  download, a CS2 started without netcon): ``"setup"`` for a few minutes;
* the verdict opens (quota met, a free or sick day, a test hold): ``"released"``.

The start runs on a worker thread; the Tk loop only drains its answer, so the
window never waits on the coach. There is no typed override.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
import logging
import queue
import threading
from traceback import format_exc
from typing import TYPE_CHECKING, Final

from gatelock import (
    Arbiter,
    GateRoot,
    GrabPolicy,
    LockConfig,
    LockWindow,
    assert_not_under_pytest,
    wait_for_turn,
)
from gatelock._queue import stronger_claims

from cs2_guard import _coach
from cs2_guard._constants import (
    LEDGER,
    POLL_INTERVAL_MS,
    RANK_CS2_GUARD,
    SETUP_CODES,
    TICK_MS,
)
from cs2_guard._lock_view import (
    build_lock,
    fill_vars,
    install_credit,
    install_demo_close,
    make_vars,
    say,
)
from cs2_guard._verdict import decide
from cs2_guard._watch import DirWatcher

if TYPE_CHECKING:
    import tkinter as tk

    from gatelock import SurfaceInfo

    from cs2_guard._verdict import Verdict

_logger: Final = logging.getLogger(__name__)
APP: Final = "cs2_guard"
REFUSALS: Final = {
    "subscribe": "⬇ Subscribe",
    "downloading": "⏳ Downloading",
    "restart": "✕ CS2 → ▶",
    "drill": "✗ Drill",
}


@dataclass(frozen=True)
class Outcome:
    """Why the window closed."""

    kind: str  # "released" | "play" | "setup" | "closed" (demo ✕) | "yield" (a higher lock came up)
    drill: str = ""
    message: str = ""


class LockRules(ABC):
    """What the lock does, whoever draws it (Tk here, Flutter in ``_flutter``)."""

    def __init__(self, verdict: Verdict, plan: dict[str, object]) -> None:
        """Nothing is on the screen yet."""
        self._closed = False
        self._polls = 0
        self._starting = False
        self._answers: queue.Queue[tuple[str, str, str]] = queue.Queue()
        self.outcome = Outcome("released")
        items = plan.get("items")
        self._items = [i for i in items if isinstance(i, dict)] if isinstance(items, list) else []
        week = plan.get("week")
        self._week = str(week.get("name", "")) if isinstance(week, dict) else ""
        self._games_first = verdict.games_ask > verdict.games
        self._watcher = DirWatcher(LEDGER.parent, {LEDGER.name})

    @abstractmethod
    def _say(self, text: str, *, error: bool = False) -> None:
        """The one status line."""

    @abstractmethod
    def _fill(self, verdict: Verdict) -> None:
        """Show the minutes of ``verdict``."""

    def _outranked(self) -> bool:
        """Whether a higher lock came up and this one has to give way itself."""
        return False

    def _let_go(self) -> None:
        """Take the window down."""

    def _finish(self, outcome: Outcome) -> None:
        if not self._closed:
            self.outcome = outcome
            self._closed = True
            self._let_go()

    def press(self, drill: str) -> None:
        """▶: ask the coach to start ``drill`` (off the window's thread)."""
        if self._starting:
            return
        self._starting = True
        self._say("Starting CS2…")
        threading.Thread(target=self._start, args=(drill,), daemon=True).start()

    def _start(self, drill: str) -> None:
        try:
            _coach.start(drill)
        except _coach.Refused as refused:
            self._answers.put(("refused", drill, refused.code))
        except _coach.CoachError as exc:
            self._answers.put(("error", drill, str(exc)))
        else:
            self._answers.put(("ok", drill, ""))

    def answer(self, kind: str, drill: str, detail: str) -> None:
        """The coach's reply to a press (the window's thread)."""
        self._starting = False
        if kind == "ok" or (kind == "refused" and detail == "busy"):
            _logger.info("session %s: letting go to play", drill)
            self._finish(Outcome("play", drill))
        elif kind == "refused" and detail in SETUP_CODES:
            _logger.warning("coach wants a desktop fix first: %s", detail)
            self._finish(Outcome("setup", drill, REFUSALS[detail]))
        elif kind == "refused":
            self._say(REFUSALS.get(detail, f"✗ Coach: {detail}"), error=True)
        else:
            _logger.error("the coach failed to start %s: %s", drill, detail)
            self._say(f"⚠ Coach: {detail}", error=True)

    def _turn(self, ms: int) -> None:
        """What is due ``ms`` after the last turn: answers, then the day's minutes."""
        while True:
            try:
                reply = self._answers.get_nowait()
            except queue.Empty:
                break
            self.answer(*reply)
        self._polls += ms
        if self._polls >= POLL_INTERVAL_MS or self._watcher.changed.is_set():
            self._watcher.changed.clear()
            self._polls = 0
            self._refresh()

    def _refresh(self) -> None:
        # a higher-ranked lock armed after this one (tutor, 150): step back so the gate re-arms
        # behind it (kuhy, 2026-12-19: "tutor lock should happen BEFORE cs2")
        if self._outranked():
            _logger.info("yielding to a higher-ranked lock")
            self._finish(Outcome("yield"))
            return
        verdict = decide()
        if not verdict.locked:
            _logger.info("released: %s", verdict.reason)
            self._finish(Outcome("released", message=verdict.reason))
            return
        self._fill(verdict)


class Cs2Lock(LockRules):
    """Armed at construction; :meth:`run` blocks until the lock releases."""

    def __init__(self, verdict: Verdict, plan: dict[str, object], *, production: bool) -> None:
        """Arm the lock. Demo mode (the default) uses a local grab and a ✕."""
        assert_not_under_pytest("the cs2-guard lock")
        self._demo = not production
        super().__init__(verdict, plan)
        config = LockConfig(
            mode="hard",
            overrideredirect=True,
            grab=GrabPolicy(kind="global" if production else "local", disable_vt=production),
            app_name=APP,
            rank=RANK_CS2_GUARD,
        )
        self.root = GateRoot()
        self.root.title(APP)
        self._vars = make_vars(self.root)
        fill_vars(self._vars, verdict)
        if plan.get("error"):
            self._say(f"⚠ Coach: {plan['error']} · 🎮 ✓", error=True)
        arbiter = Arbiter(
            APP, RANK_CS2_GUARD,
            grab=config.resolved_grab(), disable_vt=config.resolved_disable_vt(),
        )
        arbiter.publish()
        self._arbiter = arbiter
        # yields to a higher lock armed later, unless the queue's runaway backstop already armed it
        self._yields = production and not wait_for_turn(arbiter).timed_out
        arbiter.acquire_holder()
        self._lock = LockWindow(self.root, config, hooks=self, arbiter=arbiter)
        self._lock.setup()
        self._lock.grab_input()
        self.root.after(TICK_MS, self._tick)

    def build_surface(self, parent: tk.Misc, surface: SurfaceInfo) -> None:
        """Paint one output; every output shows the same column."""
        del surface
        build_lock(parent, self._vars, self._items, self.press, week=self._week,
                   games_first=self._games_first)
        install_credit(parent)
        if self._demo:
            install_demo_close(parent, self._demo_close)

    def teardown_surface(self, surface: SurfaceInfo) -> None:
        """Nothing per-surface to forget."""

    def on_focus_ready(self, surface: SurfaceInfo | None) -> None:
        """No entry to focus: the buttons take clicks."""

    def on_callback_error(self) -> None:
        """A Tk callback raised: log it and keep the lock up."""
        _logger.error("a Tk callback raised inside the lock:\n%s", format_exc())

    def on_close(self) -> None:
        """Every exit path: stop the watcher."""
        self._watcher.close()

    def _tick(self) -> None:
        self._turn(TICK_MS)
        if not self._closed:
            self.root.after(TICK_MS, self._tick)

    def _demo_close(self) -> None:
        self._finish(Outcome("closed"))

    def _say(self, text: str, *, error: bool = False) -> None:
        say(self._vars, text, error=error)

    def _fill(self, verdict: Verdict) -> None:
        fill_vars(self._vars, verdict)

    def _outranked(self) -> bool:
        return self._yields and bool(stronger_claims(self._arbiter))

    def _let_go(self) -> None:
        self._lock.close()

    def run(self) -> Outcome:
        """Hand control to Tk until the lock lets go; say why."""
        self._lock.run()
        return self.outcome
