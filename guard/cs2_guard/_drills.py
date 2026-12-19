# Copyright (c) 2026 Krzysztof Rudnicki. MIT License.
"""The coach's drill gates: until every drill in play has passed its gate, the week's games are capped.

kuhy, 2026-12-19: "are you sure we should have a total of 3hr of games a week? I still did
not master ... all peek drills", then "60 minutes" with the gates' percentages kept. The plan
(``drills/drills.json`` ``games_h_until_gates``) and the logged sessions (``data/tracker.json``)
are the coach's; the judging is ``coach.today.gates_passed``, loaded from its file (it needs
only the standard library), so the lock and the coach app never disagree.
"""

from __future__ import annotations

from datetime import date
import importlib.util
import json
from typing import TYPE_CHECKING, Any, Final

from cs2_guard._constants import COACH

if TYPE_CHECKING:
    from pathlib import Path
    from types import ModuleType

PLAN: Final = COACH / "drills" / "drills.json"
TRACKER: Final = COACH / "data" / "tracker.json"
TODAY: Final = COACH / "coach" / "today.py"
_cache: dict[tuple[object, ...], int | None] = {}
_module: list[ModuleType] = []


def _today() -> ModuleType:
    if not _module:
        spec = importlib.util.spec_from_file_location("cs2_coach_today", TODAY)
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


def _stamp(path: Path) -> int:
    try:
        return path.stat().st_mtime_ns
    except FileNotFoundError:
        return 0


def week_cap(day: date) -> int | None:
    """The game minutes ``day``'s week asks at most; None: every gate passed (or no cap in the plan).

    Read again whenever the plan, a drill or the tracker changes. OSError / ValueError when the
    coach's files can't be read (no tracker: no sessions yet)."""
    key = (day, _stamp(PLAN), _stamp(TRACKER), *(_stamp(p) for p in sorted((PLAN.parent / "drill").glob("*.json"))))
    if key not in _cache:
        plan = _plan()
        cap = plan.get("games_h_until_gates")
        sessions = json.loads(TRACKER.read_text()).get("sessions", []) if TRACKER.exists() else []
        passed = cap is None or _today().gates_passed(plan, sessions, day)
        _cache.clear()
        _cache[key] = None if passed else round(float(cap) * 60)
    return _cache[key]
