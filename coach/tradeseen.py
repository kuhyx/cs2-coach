"""Trade drill: seen means a head trace or a hit, not Game.Spotted (plugins/TradeDrill/TradeDrill.Seen.cs).

Review 1797711430: on spot 2 (950 u down a dark tunnel) 6 of 12 missed_unseen reps had hits on the killer (one: 81
damage in 5 hits, saw_s null), because the radar's Game.Spotted fails at that range and light; the long swing's killer
clock, which starts at saw_s, never started properly. The plugin now sets saw_s at the first tick 2 of 3 traces from his
eye to the killer's head, neck and shoulder reach him (as the crosshair drill since idea 1797519772-0), or at his first
hit, whichever comes first; Game.Spotted only on a server without traces. A rep with a hit is never missed_unseen. Every
rep row logs "saw_by": "trace", "hit" or "spotted"; null when saw_s is null.
"""
from __future__ import annotations

FIELDS = ("saw_by",)
BY = ("trace", "hit", "spotted")
CHECK = "saw_s came with its saw_by (trace|hit|spotted), and a rep with hits on the killer saw him (never missed_unseen)"


def fine(r: dict) -> bool:
    """A rep row's saw_by names what said he saw the killer (none: never), and a hit means he saw him."""
    by, saw = r.get("saw_by"), r.get("saw_s")
    if (by is None) is not (saw is None) or by is not None and by not in BY:
        return False
    return not ((r.get("my_hits") or 0) > 0 and (saw is None or r.get("result") == "missed_unseen"))


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's: every rep's saw_by, and some rep saw him by a trace."""
    return [(CHECK, bool(reps) and all(fine(r) for r in reps) and any(r.get("saw_by") in BY[:2] for r in reps))]
