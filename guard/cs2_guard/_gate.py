# Copyright (c) 2026 Krzysztof Rudnicki. MIT License.
"""Decide, lock while minutes are owed, let go for a session, lock again if it stalls.

One loop per run (the service): judge the day; locked -> the lock window; a
▶ press -> the play phase (``_strip.run_play``); a stalled session -> the
coach session is dropped and the day is judged again, so the lock returns.
The loop ends only when the verdict is open (quota met, free/sick day, before
the plan or 09:00), or nothing is owed under a test hold. A running session
found at arming time (started from the coach app) goes straight to play.
"""

from __future__ import annotations

import logging
import time
from typing import TYPE_CHECKING, Final

from gatelock import wait_for_x_server
from gatelock.morning_session import (
    MORNING_RETRY_SECONDS,
    MORNING_SESSION_FILE,
    morning_skip,
)
from gatelock.night_lockdown import NIGHT_LOCKDOWN_STAMP, evening_lockdown_today

from cs2_guard import _coach, _flutter, _standdown, _strip
from cs2_guard._lock import Cs2Lock
from cs2_guard._play import Back
from cs2_guard._verdict import decide

if TYPE_CHECKING:
    from collections.abc import Callable

    from cs2_guard._lock import Outcome

__all__ = ["gate_hold", "run_gate"]

_logger: Final = logging.getLogger(__name__)


def gate_hold(*, wait: bool) -> object | None:
    """Why this run must not lock, or None: the morning carrot, then the night."""
    skip = morning_skip(MORNING_SESSION_FILE, wait=wait, retry_seconds=MORNING_RETRY_SECONDS)
    if skip:
        return skip
    locked_at = evening_lockdown_today(NIGHT_LOCKDOWN_STAMP)
    if locked_at is None:
        return None
    return f"night lockdown already locked tonight at {locked_at:%H:%M}"


def plan() -> dict[str, object]:
    """Today's drill list from the coach; ``{"error": ...}`` when it cannot answer."""
    try:
        return _coach.today()
    except _coach.CoachError as exc:
        _logger.exception("the coach cannot list today's drills")
        return {"items": [], "error": str(exc)}


def names(today: dict[str, object]) -> dict[str, str]:
    """Drill id -> name, for the strip."""
    items = today.get("items")
    out = {"match": "Ranked"}
    for item in items if isinstance(items, list) else []:
        if isinstance(item, dict):
            out[str(item.get("drill"))] = str(item.get("name") or item.get("drill"))
    return out


def running() -> dict[str, object] | None:
    """The coach's running session, if any (None also when it cannot tell)."""
    try:
        return _coach.live()
    except _coach.CoachError:
        _logger.warning("cannot ask the coach for a running session", exc_info=True)
        return None


def _drop_session(why: str) -> None:
    _logger.warning("the session stalled (%s): dropping it, the lock returns", why)
    try:
        _coach.abort(why)
    except (_coach.CoachError, _coach.Refused):
        _logger.exception("could not drop the coach session")


def _play(drill: str, today: dict[str, object]) -> None:
    back, why = _strip.run_play(drill, names(today))
    _logger.info("play phase over: %s (%s)", back.value, why)
    if back is Back.RELOCK:
        _drop_session(why)


def _lock(verdict_today: object, today: dict[str, object], *, production: bool) -> Outcome:
    if production:
        wait_for_x_server()
    return _flutter.WINDOWS.show(
        lambda: _flutter.FlutterLock(verdict_today, today, production=production).run(),  # type: ignore[arg-type]
        lambda: Cs2Lock(verdict_today, today, production=production).run(),  # type: ignore[arg-type]
    )


def run_gate(*, production: bool, sleep: Callable[[float], None] = time.sleep) -> int:
    """Lock while CS2 minutes are owed today. Exit 0 once the day is open."""
    while True:
        verdict = decide()
        if verdict.held:
            if not decide(honor_hold=False).locked:
                _logger.info("not locking: %s and nothing owed", verdict.reason)
                return 0
            _logger.info("standing down: %s; re-judging when it ends", verdict.reason)
            while _standdown.active():
                sleep(_standdown.wait_s())
            continue
        if not verdict.locked:
            _logger.info("not locking: %s", verdict.reason)
            return 0
        hold = gate_hold(wait=production)
        if hold:
            _logger.warning("not locking yet: %s; %s", verdict.reason, hold)
            return 0
        today = plan()
        live = running()
        if live is not None and live.get("drill"):
            _logger.info("a session is already running: watching it")
            _play(str(live["drill"]), today)
            continue
        _logger.warning("locking: %s (%d/%d min)", verdict.reason, verdict.minutes, verdict.quota)
        outcome = _lock(verdict, today, production=production)
        if outcome.kind == "closed":
            return 0
        if outcome.kind == "play":
            _play(outcome.drill, today)
        elif outcome.kind == "setup":
            _strip.run_setup(outcome.message)
