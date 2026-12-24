# Copyright (c) 2026 Krzysztof Rudnicki. MIT License.
"""The coach's drill gates: until every drill in play has passed its gate, the week's games are capped.

kuhy, 2026-12-19: "are you sure we should have a total of 3hr of games a week? I still did
not master ... all peek drills", then "60 minutes" with the gates' percentages kept. The plan
(``drills/drills.json`` ``games_h_until_gates``) and the logged sessions (``data/tracker.json``)
are the coach's; the judging is ``coach.weekhours.gates_passed``, loaded from its file (it needs
only the standard library), so the lock and the coach app never disagree.

The week's minutes too (kuhy, 2026-12-19: "if a lock requires me to do n minutes it should require
me to do n minutes and that should be it"): the plan week's drill hours (his own for the week, set in
the app, else the plan's) plus its game hours (``coach.weekhours.lock_minutes``), spread over its days
in the quota tiers' proportions (``quota``).
"""

from __future__ import annotations

from datetime import date
import importlib.util
import json
from typing import TYPE_CHECKING, Any, Final

from cs2_guard._constants import COACH, LEDGER, quota_for

if TYPE_CHECKING:
    from pathlib import Path
    from types import ModuleType

PLAN: Final = COACH / "drills" / "drills.json"
TRACKER: Final = COACH / "data" / "tracker.json"
SYNCED_TRACKER: Final = LEDGER.with_name("tracker_synced.json")
"""Another PC's tracker facts (``_sync``), read while this PC has no tracker of its own."""
TODAY: Final = COACH / "coach" / "weekhours.py"
_cache: dict[tuple[object, ...], tuple[dict[str, Any], list[dict[str, Any]], int | None]] = {}
_module: list[ModuleType] = []


def _tracker() -> Path:
    return TRACKER if TRACKER.exists() else SYNCED_TRACKER


def _today() -> ModuleType:
    if not _module:
        spec = importlib.util.spec_from_file_location("cs2_coach_weekhours", TODAY)
        if spec is None or spec.loader is None:
            raise ImportError(TODAY)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _module.append(mod)
    return _module[0]


def _plan() -> dict[str, Any]:
    """The plan with each drill entry in full (``coach.drillplan.read``)."""
    plan: dict[str, Any] = json.loads(PLAN.read_text())
    plan["drills"] = [json.loads((PLAN.parent / "drill" / f"{d}.json").read_text()) if isinstance(d, str)
                      else d for d in plan.get("drills", [])]
    return plan


def _settings() -> dict[str, Any]:
    """The tracker's settings: the start day and the week drill hours he set (``coach.gui_data.plan``)."""
    got: dict[str, Any] = json.loads(_tracker().read_text()).get("settings") or {} if _tracker().exists() else {}
    return got


def _stamp(path: Path) -> int:
    try:
        return path.stat().st_mtime_ns
    except FileNotFoundError:
        return 0


def _read(day: date) -> tuple[dict[str, Any], list[dict[str, Any]], int | None]:
    """(plan, sessions, the week's game cap in minutes or None), read again whenever the plan, a drill
    or the tracker changes. OSError / ValueError when the coach's files can't be read."""
    key = (day, _stamp(PLAN), _stamp(_tracker()), *(_stamp(p) for p in sorted((PLAN.parent / "drill").glob("*.json"))))
    if key not in _cache:
        plan, settings = _plan(), _settings()
        if settings.get("start_date"):
            plan["start_date"] = settings["start_date"]
        if settings.get("week_drills_h"):
            plan["week_drills_h"] = dict(settings["week_drills_h"])
        cap = plan.get("games_h_until_gates")
        sessions = json.loads(_tracker().read_text()).get("sessions", []) if _tracker().exists() else []
        passed = cap is None or _today().gates_passed(plan, sessions, day)
        _cache.clear()
        _cache[key] = (plan, sessions, None if passed else round(float(cap) * 60))
    return _cache[key]


def week_cap(day: date) -> int | None:
    """The game minutes ``day``'s week asks at most; None: every gate passed (or no cap in the plan).
    OSError / ValueError when the coach's files can't be read (no tracker: no sessions yet)."""
    return _read(day)[2]


def quota(day: date) -> int:
    """The minutes ``day`` asks: the plan week's (drill + game minutes, ``lock_minutes``) spread over its
    7 days in ``quota_for``'s proportions (40 Tue-Thu, 80 Mon/Fri, 130 Sat/Sun of 540), exact to the
    minute over the week; hours he set mid-week change only that day on (``shares``: the days behind
    him keep what they asked). A week without drill hours, or coach files that can't be read: ``quota_for``."""
    try:
        plan, sessions, _ = _read(day)
        mod = _today()
        total = mod.lock_minutes(plan, sessions, day)
        if total is None:
            return quota_for(day)
        first = mod.week_start(plan, day)
        days = [date.fromordinal(first.toordinal() + k) for k in range(7)]
        base = mod.lock_minutes(plan, sessions, day, mine=False)  # the week before he set it
        base = total if base is None else base
        got: int = mod.shares(plan, day, [quota_for(x) for x in days], total, base)[days.index(day)]
    except (OSError, ValueError, KeyError, TypeError, ImportError):
        return quota_for(day)
    return got
