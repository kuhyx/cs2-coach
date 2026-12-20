"""Where a bot e2e's seconds go (tools/peekserver/e2e.py): each phase's seconds, one line at the end.

kuhy 2026-12-18: "the entire thing should not take longer than 1 minute". mark(name) books the time since the
last mark to `name`; a name marked twice adds up. The e2e's phases: slot (waiting for a free test server),
sync (the copy of the live server), build (the plugin), boot (the server up and the session started), play
(the session to its end), stop (the server down), checks (the demos and the rows).
"""
from __future__ import annotations

import time

_last = time.monotonic()
_t0 = _last
_spent: dict[str, float] = {}


def start() -> None:
    """A new run: nothing booked yet."""
    global _last, _t0
    _last = _t0 = time.monotonic()
    _spent.clear()


def mark(name: str) -> None:
    """The seconds since the last mark belong to `name`."""
    global _last
    now = time.monotonic()
    _spent[name] = _spent.get(name, 0.0) + now - _last
    _last = now


def report() -> str:
    """`phases: slot 0.0 s, sync 0.1 s, ..., total 61.2 s` (the marks so far, in order)."""
    parts = [f"{name} {s:.1f} s" for name, s in _spent.items()]
    return "phases: " + ", ".join([*parts, f"total {_last - _t0:.1f} s"])
