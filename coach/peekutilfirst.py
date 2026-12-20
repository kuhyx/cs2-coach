"""A util-first win (plugins/PeekReplay/PeekReplay.UtilFirst.cs), [1797709033582-0].

Round review 1797709033582 (round 6): he died in Connector with the HE unthrown; round 9: "I had molly and HE but
completely disregarded them"; round 20: he peeked holding an HE; 3 of his 12 deaths that match had utility in hand.
Builds on coach.peeknadeuse (idea 1797709033577-0: the grenades he died holding, a useful throw) and
coach.peeknadefight (idea 1797709033579-0: an HE or a molly within 300 u of the bot is useful). A throw is util first
("util_first") when it was useful and thrown before his first shot; only such a win clears a nade spot, and its
result line says "WON, used your HE first". Every rep logs "util_first" and "nade_land_dist" (his first grenade's burst
to the bot, u; null: none burst). The staged nade rep's flash (coach.peeknadeuse) is util first.
"""
from __future__ import annotations

LOGGED = "every rep logs util_first (a useful throw before his first shot, on a nade spot) and nade_land_dist"
RULE = "a counted win on a nade spot was util first"
STAGED = "the staged nade rep's flash was util first, its burst's distance to the bot logged"


def _num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0


def _first(r: dict) -> bool | None:
    """util_first as the row's own fields say it: a nade spot's useful throw, no shot of his before it (None: the
    throw and his first shot in the same 0.01 s, either way)."""
    shot, t = r.get("first_shot_t"), r.get("nade_t")
    if not (r.get("nade_spot") is True and r.get("nade_useful") is True and _num(t)):
        return False
    return True if shot is None else None if shot == t else _num(shot) and t < shot


def _row(r: dict) -> bool:
    d, first = r.get("nade_land_dist", ""), _first(r)
    return (isinstance(r.get("util_first"), bool) and (first is None or r["util_first"] is first)
            and (d is None or _num(d) and r.get("nade_used") is True))


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    taken = [r for r in reps if "nade_spot" in r]
    return [(LOGGED, bool(taken) and all(_row(r) for r in taken)),
            (RULE, bool(taken) and all(r.get("util_first") is True for r in taken
                                       if r.get("counted") is True and r.get("nade_spot") is True)),
            (STAGED, any(r.get("test_nade") is True and r.get("util_first") is True and _num(r.get("nade_land_dist"))
                         for r in reps))]
