# Copyright (c) 2026 Krzysztof Rudnicki. MIT License.
"""Talk to cs2-coach through its CLI (its own venv; it owns CS2 and the GSI feed).

* ``today()``  -> ``python -m coach.today``: today's drill list (what to press next).
* ``start(id)`` -> ``python -m coach.practice --start ID``: launch CS2 on the drill.
* ``live()``   -> ``python -m coach.practice --live``: the running session or None.
* ``abort()``  -> ``python -m coach.practice --abort --why WHY``: drop it.

Every call has a short leash. A refusal comes back as :class:`Refused` with
the coach's code (``subscribe``, ``restart``, ``busy``, ...) for the lock to show.
"""

from __future__ import annotations

import json
import logging
import subprocess
from typing import Final

from cs2_guard._constants import COACH, COACH_PYTHON, COACH_TIMEOUT_S

_logger: Final = logging.getLogger(__name__)
_REFUSED: Final = 3


class CoachError(RuntimeError):
    """The coach could not be asked (missing, crashed, timed out, bad output)."""


class Refused(Exception):  # noqa: N818 - a normal outcome, not an error
    """The coach said no; ``code`` is its reason."""

    def __init__(self, code: str, detail: object = None) -> None:
        super().__init__(code)
        self.code, self.detail = code, detail


def _call(*args: str) -> object:
    cmd = [str(COACH_PYTHON), "-m", *args]
    try:
        done = subprocess.run(cmd, cwd=COACH, capture_output=True, text=True,
                              timeout=COACH_TIMEOUT_S, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise CoachError(f"{args[0]}: {exc}") from exc
    try:
        out = json.loads(done.stdout.strip().splitlines()[-1]) if done.stdout.strip() else None
    except ValueError as exc:
        raise CoachError(f"{args[0]}: bad output") from exc
    if done.returncode == _REFUSED and isinstance(out, dict):
        raise Refused(str(out.get("error")), out.get("detail"))
    if done.returncode != 0:
        _logger.error("%s failed: %s", args[0], done.stderr.strip()[-400:])
        raise CoachError(f"{args[0]}: exit {done.returncode}")
    return out


def today() -> dict:
    out = _call("coach.today")
    if not isinstance(out, dict):
        raise CoachError("coach.today: not an object")
    return out


def start(drill: str) -> dict:
    out = _call("coach.practice", "--start", drill)
    if not isinstance(out, dict):
        raise CoachError("start: not an object")
    return out


def live() -> dict | None:
    out = _call("coach.practice", "--live")
    return out if isinstance(out, dict) else None


def next_drill(plan: dict) -> dict | None:
    """The first drill on today's list not yet done; after all of them, the first again (more reps)."""
    items = plan.get("items") or []
    return next((i for i in items if not i.get("done")), items[0] if items else None)


def abort(why: str) -> None:
    """Drop the running session (the lock came back: it starts over); `why` goes on its history row."""
    _call("coach.practice", "--abort", "--why", why)
