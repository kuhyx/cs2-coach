"""Strafe drill: a click level that steps down to 150 ms (idea 1798650060-1, plugins/StrafeDrill/StrafeDrill.Level.cs).

Review 1798650060: the finish line was 10 COUNTERs and he got 0 in 45 reps; his real taps came a median 347 ms before
the shot, too far from 150 to feel any progress. session() writes "click_level", the ms to beat: START at first, then
where his last session's reps left it (start(): the last real rep row's "click_next", so it needs no end row and no
file of its own; it never rises). A FAST is a real tap (pressed within REAL_MS of letting go) at most the level before a
first shot not on the move; a COUNTER is always one. NEED FASTs in the last WINDOW reps with a shot step it down STEP
ms, at least FLOOR, and the window starts over (a new session's too). The finish line (coach.strafegoal) counts FASTs,
each judged against the level it was shot at, so a step down keeps the count; at FLOOR only a COUNTER counts. The gate
and the score are unchanged. A row without the fields (before this idea) is no FAST and moves nothing.
"""
from __future__ import annotations

from coach import strafeflowrows

START, STEP, FLOOR = 350, 50, 150  # ms (plugin ClickStep, ClickFloor)
NEED, WINDOW = 6, 10               # plugin ClickNeed, ClickWindow
REAL_MS = 80                       # plugin PeekCounterS
CHECK = "click level: each FAST was a real tap inside the level, 6 of the last 10 stepped it down 50 ms, its sentence 'FAST n/99'"


def start(rows: list[dict] | None = None) -> int:
    """The next session's level from the plugin's past `rows` (None: its results.jsonl)."""
    rs = strafeflowrows.past_rows("strafe") if rows is None else rows
    return next((max(FLOOR, r["click_next"]) for r in reversed(rs) if isinstance(r.get("click_next"), int) and not r.get("test")), START)


def real(r: dict) -> bool:
    """The last tap before the shot was his stop: the plugin's word, else (old rows) by tap_ms and up_ms."""
    t, u = r.get("tap_ms"), r.get("up_ms")
    return r["click_real"] is True if "click_real" in r else None not in (t, u) and abs(t - u) <= REAL_MS


def fast(r: dict, level: int) -> bool:
    """A FAST at `level` (Fast in the plugin)."""
    return r.get("moving") is False and (r.get("stop") == "counter" or level > FLOOR and real(r) and r["tap_ms"] <= level)


def ladder(first: int, reps: list[dict]) -> list[int]:
    """The level each rep is judged against from `first`, and the level after the last."""
    out, last = [first], []
    for r in reps:
        level = out[-1]
        if r.get("moving") is not None:
            last = [*last, fast(r, level)][-WINDOW:]
            if level > FLOOR and sum(last) >= NEED:
                level, last = max(FLOOR, level - STEP), []
        out.append(level)
    return out


def score(reps: list[dict]) -> dict:
    """"click_level_start", "click_level_end" and "fasts" (None: no level)."""
    own = [r for r in reps if r.get("click_level")]
    return {"click_level_start": own[0]["click_level"] if own else None, "click_level_end": own[-1]["click_next"] if own else None,
            "fasts": own[-1]["fasts"] if own else None}


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's, from START: the ladder, each FAST and the count; one FAST at least said so."""
    steps, n, ok, said = ladder(START, reps), 0, bool(reps), 0
    for r, level, after in zip(reps, steps, steps[1:]):
        f = fast(r, level)
        n += f
        ok = ok and (r.get("click_level"), r.get("click_next"), r.get("fast"), r.get("fasts")) == (level, after, f, n)
        if f and r["stop"] != "counter" and r.get("result") not in ("unfinished", "sprayed"):  # those outrank it
            ok, said = ok and r.get("hud_result") == f"FAST {n}/99", said + 1
    return [(CHECK, ok and said > 0)]
