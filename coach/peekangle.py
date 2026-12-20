"""Utility first at his angle, not a dry peek (plugins/PeekReplay/PeekReplay.Angle.cs), [1797709033586-0].

Round review 1797709033586 (round 18): he died holding an HE and a smoke at 34 HP, 4v2; "the smoke on his angle would
have let you wait or fall back safely". Builds on coach.peeknadeuse (nade spots: a win counts only after a useful throw)
and coach.peeknadefight (an HE or fire within 300 u of the bot is useful). A death holding a smoke makes a nade spot
too, and a smoke bursting within SMOKE_LINE_U of the line from his eye to the bot, before the bot saw him and before his
first shot, is a useful throw. Every row logs "util_thrown" (each grenade he threw, in order) and "smoke_line_dist"
(his nearest smoke burst to that line, u; null: none). The self-test stages one rep whose smoke bursts on the line
("test_smoke").
"""
from __future__ import annotations

SMOKE_LINE_U = 150.0  # Angle.cs SmokeLineU
LOGGED = "every rep logs util_thrown (his grenades thrown, in order, the first one nade_kind) and smoke_line_dist"
RULE = f"a useful throw that was only smokes burst within {SMOKE_LINE_U:.0f} u of his line to the bot"
STAGED = "the staged smoke rep's smoke on his line to the bot was a useful throw"


def _num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0


def _row(r: dict) -> bool:
    thrown, d = r.get("util_thrown"), r.get("smoke_line_dist", -1)
    if not isinstance(thrown, list) or not (d is None or _num(d)) or bool(thrown) != (r.get("nade_used") is True):
        return False
    return not thrown or thrown[0] == r.get("nade_kind")


def _ruled(r: dict) -> bool:
    thrown = r.get("util_thrown") or []
    if r.get("nade_useful") is True and thrown and all(k == "smokegrenade" for k in thrown):
        return _num(r.get("smoke_line_dist")) and r["smoke_line_dist"] <= SMOKE_LINE_U
    return True


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    taken = [r for r in reps if "nade_spot" in r]
    return [(LOGGED, bool(taken) and all(_row(r) for r in taken)),
            (RULE, bool(taken) and all(_ruled(r) for r in taken)),
            (STAGED, any(r.get("test_smoke") is True and "smokegrenade" in (r.get("util_thrown") or []) and r.get("nade_useful") is True
                         and _num(r.get("smoke_line_dist")) and r["smoke_line_dist"] <= SMOKE_LINE_U for r in reps))]
