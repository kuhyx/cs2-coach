"""A rep he starts in view of: the bot holds fire until the grace runs out (plugins/XhairReplay/XhairReplay.Void.cs,
idea 1797771641-2).

Review 1797771641 (Dust2): on spot 14 (a 43 degree flick, grace 0.61 s) rows 26 and 61 ended in his death 0.2 s into the
rep with no shot fired; on spot 1 (108 degrees, grace 1.15 s) rows 9 and 48 at 1.02 s with no shot. Nobody wins a rep
like that, yet each counted as a loss in the spot's recent list and in the gate.

A rep in view from its start ("start_visible") releases the bot no earlier than its grace + HOLD_S ("fire_from", s into
the rep; his hit on the bot still releases it at once). Rows log "engaged_s" and "engaged_by" (when and why the bot was
released, null: never). If he dies before the grace ran out anyway, the row's result is "void": it counts nowhere,
neither in the score (reps, runs, test laps, spots, gate) nor in the plugin's recent lists (past()), and the plugin
plays the same spot again (no tally step). score() reports how many as "void".

The self-test stages one (XhairReplay.Void.cs TestDie): once TEST_VOID_AFTER reps counted, the bot playing him dies
TEST_DIE_S into the first rep in view from its start, the bot held; staged_ok checks that rep in the e2e.
"""
from __future__ import annotations

VOID = "void"
HOLD_S = 0.2     # XhairReplay.Void.cs FlickHoldS: past the grace before the bot may fire
TICK_S = 0.02    # a tick's slack (64 tick: 0.016 s) and the rows' 2-decimal rounding
CHECK_HOLD = "a rep in view from its start: the bot held fire until its grace + 0.2 s (unless he hit it)"
TEST_DIE_S = 0.3        # XhairReplay.Void.cs TestDieS
TEST_VOID_AFTER = 2     # XhairReplay.Void.cs TestVoidAfter
CHECK_STAGED = ("the staged early death (0.3 s into a rep in view from its start, the bot held): that rep \"void\", "
                "the same spot played next, counted nowhere (the plugin's reps, test lap step and the score)")
CHECK_VOID = "void exactly when he died before the grace of a rep in view from its start"


def counted(r: dict) -> bool:
    """A rep row that counts: it has a result, and the result is not "void"."""
    return "result" in r and r["result"] != VOID


def past(mp: str) -> list[dict]:
    """His earlier xhair reps on `mp` that count (no void ones), oldest first (coach.history)."""
    from coach import history
    return [r | {"_date": h.get("date")} for h in history.load() if h.get("drill") == "xhair"
            for r in h.get("rows") or [] if r.get("map") == mp and counted(r)]


def _num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _hold_ok(r: dict) -> bool:
    ff, es = r.get("fire_from"), r.get("engaged_s")
    if not r.get("start_visible"):
        return ff is None
    return (_num(ff) and _num(r.get("grace")) and abs(ff - (r["grace"] + HOLD_S)) <= TICK_S
            and (es is None or r.get("engaged_by") == "got hit" or (_num(es) and es >= ff - TICK_S)))


def hold_ok(reps: list[dict]) -> bool:
    """The self-test's check: a rep in view from its start was played (the turned flick spot), and every one logs
    fire_from = grace + HOLD_S with the bot released no earlier (or by his hit); other reps log no fire_from."""
    rs = [r for r in reps if "result" in r]
    return any(r.get("start_visible") and _num(r.get("fire_from")) for r in rs) and all(map(_hold_ok, rs))


def void_ok(reps: list[dict]) -> bool:
    """The self-test's check: a rep in view from its start was played; a "void" rep was in view from its start and
    ended before its grace; no rep in view from its start was "lost" before its grace."""
    def early(r: dict) -> bool:
        return bool(r.get("start_visible")) and _num(r.get("secs")) and _num(r.get("grace")) and r["secs"] < r["grace"] + TICK_S
    return any(r.get("start_visible") for r in reps if "result" in r) and all(
        early(r) for r in reps if r.get("result") == VOID) and not any(
        r.get("result") == "lost" and r.get("start_visible") and _num(r.get("secs")) and _num(r.get("grace"))
        and r["secs"] < r["grace"] - TICK_S for r in reps)


def staged_ok(rows: list[dict]) -> bool:
    """The self-test's check on every row: one "void" rep, in view from its start, the bot never released, dead
    TEST_DIE_S in; the next rep is the same spot (and the same test lap step); the plugin's end row counts every rep
    but it, and so does the score, with no loss for it."""
    from coach.xhairscore import score
    rs = [r for r in rows if "result" in r]
    at = [i for i, r in enumerate(rs) if r["result"] == VOID]
    end = [r for r in rows if r.get("event") in ("complete", "timeup")]
    if len(at) != 1 or at[0] + 1 >= len(rs) or len(end) != 1:
        return False
    v, nxt, g, n = rs[at[0]], rs[at[0] + 1], score(rows), sum(map(counted, rs))
    return (bool(v.get("start_visible")) and v.get("engaged_s") is None and _num(v.get("secs"))
            and TEST_DIE_S - TICK_S <= v["secs"] < (v.get("grace") or 0)
            and all(nxt.get(k) == v.get(k) for k in ("spot", "label", "test", "test_rep"))
            and end[0].get("reps") == n == g["reps"] and g["void"] == 1 and VOID not in g["fails"])


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    return [(CHECK_HOLD, hold_ok(rows)), (CHECK_VOID, void_ok(rows)), (CHECK_STAGED, staged_ok(rows))]
