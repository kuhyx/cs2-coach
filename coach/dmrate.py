"""Rule deathmatch: kills per opening (review 1797531901: 42.3 % of his first shots were released
stops, which pass the "not moving" test, and he could not see whether his counter-strafed
openings win more fights; kills per opening make the counter-strafe a scoring edge, not a rule).

count(): rules["kills_by_opening"], his kills (every gun's) by the class of the first shot that
opened their fight (coach.dmopen.opening: counter, release, still, moving), and
rules["shots_by_opening"], his first shots by the same class. An opening's kill rate is its kills
per 100 of its first shots (a burst that kills two in one fight counts both).
line(): the review line's "; kill rate per opening: counter 31 % (5/16), release 18 % (4/22), still 0 % (0/9), moving 12 % (3/25)".
live(): between maps, his console's (coach.dmhint, coach.dmconsole), "Kill rate: counter 31 %, release 18 %, still 0 %, moving 12 %".
check(): from MIN_COUNTER counter-strafed openings in the session on, info only (never breaks
the rule): the counter-opening kill rate at least the release-opening one.
"""
from __future__ import annotations

from collections import Counter

CLASSES = ("counter", "release", "still", "moving")
SHOWN = CLASSES  # standing openings too (idea 1798637763-4: 0 kills from 12, and no line said so)
MIN_COUNTER = 20              # counter-strafed first shots in the session: the check from here on
CHECK = "counter-opening kill rate (%)"


def count(by: dict[str, list], shots: list[tuple[float, str]]) -> dict:
    """rules' kills and first shots by opening; {} with no first shot logged (nothing judged)."""
    if not shots:
        return {}
    n = Counter(c for _, c in shots)
    return {"kills_by_opening": {c: sum(g[2].get(c, 0) for g in by.values()) for c in CLASSES},
            "shots_by_opening": {c: n[c] for c in CLASSES}}


def rate(rules: dict, c: str) -> float | None:
    """Kills per 100 first shots of opening `c`, None with none."""
    n = (rules.get("shots_by_opening") or {}).get(c)
    return round(100 * (rules.get("kills_by_opening") or {}).get(c, 0) / n, 1) if n else None


def check(rules: dict) -> dict | None:
    """The info check (dmdrill's check format), None under MIN_COUNTER counter openings or with
    no released one to compare."""
    if (rules.get("shots_by_opening") or {}).get("counter", 0) < MIN_COUNTER or (rel := rate(rules, "release")) is None:
        return None
    return {"what": CHECK, "value": rate(rules, "counter"), "limit": rel, "higher": True, "ok": None, "info": True}


def _each(rules: dict, n: bool) -> str | None:
    if "shots_by_opening" not in rules:
        return None
    k, s = rules["kills_by_opening"], rules["shots_by_opening"]
    return ", ".join(f"{c} -" if (r := rate(rules, c)) is None else f"{c} {r:.0f} %" + (f" ({k[c]}/{s[c]})" if n else "")
                     for c in SHOWN)


def line(rules: dict) -> str:
    """The review line's part, "" with no first shot logged."""
    return f"; kill rate per opening: {each}" if (each := _each(rules, True)) else ""


def live(rules: dict) -> str | None:
    """His console's part between maps, None with no first shot logged."""
    return f"Kill rate: {each}" if (each := _each(rules, False)) else None
