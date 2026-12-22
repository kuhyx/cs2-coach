"""Trade drill: seen means a head trace or a hit, not Game.Spotted (plugins/TradeDrill/TradeDrill.Seen.cs).

Review 1797711430: on spot 2 (950 u down a dark tunnel) 6 of 12 missed_unseen reps had hits on the killer (one: 81
damage in 5 hits, saw_s null), because the radar's Game.Spotted fails at that range and light; the long swing's killer
clock, which starts at saw_s, never started properly. The plugin now sets saw_s at the first tick 2 of 3 traces from his
eye to the killer's head, neck and shoulder reach him (as the crosshair drill since idea 1797519772-0), or at his first
hit, whichever comes first; Game.Spotted only on a server without traces. A rep with a hit is never missed_unseen. Every
rep row logs "saw_by": "trace", "hit" or "spotted"; null when saw_s is null.

Review 1797865499: at Bombsite A a steady 1.1 s from saw_s to first_shot_s, and the rows could not tell a sliver of him
through a gap from a clear shot walked past. Each row also logs, at saw_s, "saw_pos" (his feet, [x, y, z]),
"saw_view_off_deg" (his view off the killer's head) and "saw_traces_of_3" (the clear ones of the 3 traces: 2 a sliver, 3
all of him; a hit's can be fewer; null on a server without traces), and at his first shot "shot_pos" (his feet).
"""
from __future__ import annotations

from coach.tradecue import num

FIELDS = ("saw_by", "saw_pos", "saw_view_off_deg", "saw_traces_of_3", "shot_pos")
BY = ("trace", "hit", "spotted")
CHECK = "saw_s came with its saw_by (trace|hit|spotted), and a rep with hits on the killer saw him (never missed_unseen)"
WHERE = ("every rep logged where he stood, his view off the killer's head and the clear traces of 3 when he saw him, "
         "and where he stood at his first shot")


def fine(r: dict) -> bool:
    """A rep row's saw_by names what said he saw the killer (none: never), and a hit means he saw him."""
    by, saw = r.get("saw_by"), r.get("saw_s")
    if (by is None) is not (saw is None) or by is not None and by not in BY:
        return False
    return not ((r.get("my_hits") or 0) > 0 and (saw is None or r.get("result") == "missed_unseen"))


def _pos(v: object) -> bool:
    return isinstance(v, list) and len(v) == 3 and all(num(x) for x in v)


def where(r: dict) -> bool:
    """A rep row's place, view and traces at saw_s, exactly when he saw him, and its place at his first shot, exactly
    when he shot."""
    pos, off, n = r.get("saw_pos"), r.get("saw_view_off_deg"), r.get("saw_traces_of_3")
    if (r.get("first_shot_s") is None) is not (r.get("shot_pos") is None) or r.get("shot_pos") and not _pos(r["shot_pos"]):
        return False
    if r.get("saw_s") is None:
        return pos is None and off is None and n is None
    least = {"trace": 2, "hit": 0}.get(str(r.get("saw_by")))   # spotted: this server has no trace
    return _pos(pos) and num(off) and 0 <= off <= 270 and (n is None if least is None else n in range(least, 4))


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's: every rep's saw_by, some rep saw him by a trace, and where he was."""
    return [(CHECK, bool(reps) and all(fine(r) for r in reps) and any(r.get("saw_by") in BY[:2] for r in reps)),
            (WHERE, bool(reps) and all(where(r) for r in reps))]
