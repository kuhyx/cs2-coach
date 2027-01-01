"""Trade drill: seen means the killer on his screen, by a head trace or a hit (plugins/TradeDrill/TradeDrill.Seen.cs).

Review 1797711430: on spot 2 (950 u down a dark tunnel) 6 of 12 missed_unseen reps had hits on the killer (one: 81
damage in 5 hits, saw_s null), because the radar's Game.Spotted fails at that range and light; the long swing's killer
clock, which starts at saw_s, never started properly. Hence traces: 2 of 3 from his eye to the killer's head, neck and
shoulder (as the crosshair drill since idea 1797519772-0); Game.Spotted only on a server without traces.

Review 1798831481: a clear trace is no sight when the killer is off his screen (over 53 deg off his view on 13 of 22
full-speed reps at Bombsite A). "los_s" is now the first tick the line is open (the old saw_s) and "saw_s" the first with
the line open and the head within 50 deg sideways and 30 deg up or down of his view, or his first hit. The killer's
clock starts at saw_s, or TURN_S after los_s if he never turns. A rep with los_s and no saw_s ends missed_unseen (killed
or not), flashed the way to turn at los_s, logged "los_turn" ("LEFT 55"; null when on screen then). A rep with a hit is
never missed_unseen. Every rep row logs "saw_by": "trace", "hit" or "spotted"; null when saw_s is null.

Review 1797865499: at Bombsite A a steady 1.1 s from saw_s to first_shot_s, and the rows could not tell a sliver of him
through a gap from a clear shot walked past. Each row also logs, at los_s (older rows: saw_s), "saw_pos" (his feet, [x, y, z]),
"saw_view_off_deg" (his view off the killer's head) and "saw_traces_of_3" (the clear ones of the 3 traces: 2 a sliver, 3
all of him; a hit's can be fewer; null on a server without traces), and at his first shot "shot_pos" (his feet).
Older rows have no "los_s": their saw_s is the line opening, and judges as before.
"""
from __future__ import annotations

import re

from coach.tradecue import num

TURN_S = 1.0        # TradeDrill.Seen.cs TurnS
REACT_TOL_S = 0.1   # a tick, the timer and the rounding
SLOW_REACT_S, TOP_REACT_S = 1.0, 0.4  # coach.tradesight's; the away rep's spot is slow, or began full (coach.tradefast)
TURN = re.compile(r"(LEFT|RIGHT|UP|DOWN) \d+")
FIELDS = ("los_s", "los_turn", "saw_by", "saw_pos", "saw_view_off_deg", "saw_traces_of_3", "shot_pos")
BY = ("trace", "hit", "spotted")
CHECK = "saw_s came with its saw_by (trace|hit|spotted), and a rep with hits on the killer saw him (never missed_unseen)"
WHERE = ("every rep logged where he stood, his view off the killer's head and the clear traces of 3 when the line to him "
         "opened, and where he stood at his first shot")
SCREEN = ("saw_s only with the killer on his screen, and the rep the bot played looking away ended missed_unseen with "
          "the way to turn, the killer fighting his stage's react time after he could")


def opened(r: dict) -> object:
    """When the line to the killer opened (s after the cue); an older row's saw_s."""
    return r["los_s"] if "los_s" in r else r.get("saw_s")


def clock(r: dict) -> float | None:
    """When the killer's clock could start: the killer on his screen, or the line open TURN_S; None: neither."""
    saw, los = r.get("saw_s"), r.get("los_s")
    ts = [t for t in (saw, los + TURN_S if num(los) else None) if num(t)]
    return min(ts) if ts else None  # type: ignore[type-var]


def screen(r: dict) -> bool:
    """A rep row's los_s, los_turn and saw_s as the plugin gives them: no sight before the line; on screen as it opened
    (no turn), saw_s is los_s; a line he never turned to is a missed_unseen (or void, afk). An older row: fine."""
    if "los_s" not in r:
        return True
    if "los_turn" not in r:
        return False
    los, turn, saw = r["los_s"], r["los_turn"], r.get("saw_s")
    if los is None:
        return turn is None and saw is None
    if turn is None:
        return num(los) and saw == los
    if not (num(los) and TURN.fullmatch(str(turn))):
        return False
    return r.get("result") in ("missed_unseen", "void", "afk") if saw is None else saw >= los


def away(r: dict) -> bool:
    """A rep he never turned to: missed_unseen with the way, the killer's fight his stage's react after TURN_S."""
    react = TOP_REACT_S if r.get("stage", 0) else SLOW_REACT_S
    return (r.get("result") == "missed_unseen" and r.get("saw_s") is None and r.get("los_turn") is not None
            and num(r.get("fight_s")) and r["fight_s"] - clock(r) >= react - REACT_TOL_S)


def fine(r: dict) -> bool:
    """A rep row's saw_by names what said he saw the killer (none: never), and a hit means he saw him."""
    by, saw = r.get("saw_by"), r.get("saw_s")
    if (by is None) is not (saw is None) or by is not None and by not in BY:
        return False
    return not ((r.get("my_hits") or 0) > 0 and (saw is None or r.get("result") == "missed_unseen"))


def _pos(v: object) -> bool:
    return isinstance(v, list) and len(v) == 3 and all(num(x) for x in v)


def where(r: dict) -> bool:
    """A rep row's place, view and traces at los_s, exactly when the line opened, and its place at his first shot,
    exactly when he shot."""
    pos, off, n = r.get("saw_pos"), r.get("saw_view_off_deg"), r.get("saw_traces_of_3")
    if (r.get("first_shot_s") is None) is not (r.get("shot_pos") is None) or r.get("shot_pos") and not _pos(r["shot_pos"]):
        return False
    if opened(r) is None:
        return pos is None and off is None and n is None
    if r.get("saw_s") is None:  # never on his screen: the line by 2 or 3 traces, or the radar's (no trace)
        return _pos(pos) and num(off) and 0 <= off <= 270 and (n is None or n in (2, 3))
    least = {"trace": 2, "hit": 0}.get(str(r.get("saw_by")))   # spotted: this server has no trace
    return _pos(pos) and num(off) and 0 <= off <= 270 and (n is None if least is None else n in range(least, 4))


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's: every rep's saw_by, some rep saw him by a trace, and where he was."""
    return [(CHECK, bool(reps) and all(fine(r) for r in reps) and any(r.get("saw_by") in BY[:2] for r in reps)),
            (WHERE, bool(reps) and all(where(r) for r in reps)),
            (SCREEN, all(screen(r) for r in reps) and any(away(r) for r in reps))]
