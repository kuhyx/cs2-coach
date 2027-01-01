"""Two enemies in one line are no wrong target (plugins/PeekReplay/PeekReplay.Line.cs), [1798832836-1].

Review 1798832836, Bombsite A vs Bombsite A, rep 3: his crosshair was 0.4° off the killer when he fired at 1.33 s, and
his shot at 1.51 s still ended the rep "wrong_target". coach.peekother's rule only asked which bot was nearer the
crosshair. Now his first shot is "other" only more than LINE_DEG off the killer and at least CLEAR_DEG nearer the
other man; nearer the other but not by that much is "both", and his first hit on either bot decides. Every rep logs
"first_off_killer_deg" and "first_off_other_deg". The self-test tells its staged two-bot rep's first shot "both"
("test_line"), again each two-bot rep until a hit on the killer turns one into "killer".
"""
from __future__ import annotations

LINE_DEG, CLEAR_DEG = 2.0, 1.5
ANGLES = ("first_off_killer_deg", "first_off_other_deg")
LOGGED = f"every rep logs {ANGLES[0]} and {ANGLES[1]}, both or neither"
RULE = (f"a first shot is at the other man only over {LINE_DEG:g}° off the killer and {CLEAR_DEG:g}° nearer the other;"
        " between that a hit decides")
STAGED = "the staged in-line shot waited for a hit: a hit on the killer made it his target"


def _deg(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v <= 180


def _logged(r: dict) -> bool:
    if not all(k in r for k in ANGLES):
        return False
    k, o = (r[a] for a in ANGLES)
    return k is None and o is None or bool(r.get("other")) and _deg(k) and _deg(o)


def targets(killer: float, other: float) -> tuple[str, ...]:
    """What first_target may end as for these angles ("both" until a hit says which)."""
    if not other < killer:
        return ("killer",)
    if killer > LINE_DEG and round(killer - other, 1) >= CLEAR_DEG:
        return ("other",)
    return ("both", "killer", "other")


def _ruled(r: dict) -> bool:
    k, o = (r.get(a) for a in ANGLES)
    if k is None or o is None or r.get("test_line") is True:
        return True
    return r.get("first_target") in targets(k, o)


def _staged(r: dict) -> bool:
    return r.get("test_line") is True and r.get("first_target") == "killer"


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    taken = [r for r in reps if "other" in r]
    return [(LOGGED, bool(taken) and all(_logged(r) for r in taken)),
            (RULE, bool(taken) and all(_ruled(r) for r in taken)),
            (STAGED, any(_staged(r) for r in reps))]
