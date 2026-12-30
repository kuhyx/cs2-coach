"""Counter-strafe flow: a gap target that steps down, so 0 % still shows progress (review 1797772732;
plugins/StrafeFlow/StrafeFlow.Target.cs).

His streak was 0 for all 40 stops and the score 0.0, so nothing told him whether a gap of 62 ms was
better than 109 ms. At his own pace session() writes "gap_target": his last self-paced session's
median gap_ms minus STEP_MS, at least FLOOR_MS (94 > 79). A self stop whose gap_ms is at most the
target is a hit; after RUN hits in a row the target drops STEP_MS, never under FLOOR_MS
(79 > 64 > 49 > 34 > 32); a miss or a let-go (no gap) starts the run over. Clean and the 80 % gate
are as they were. Each self stop row says "gap_target" (the target it was judged against), "gap_hit"
and "said" (the result line: "LATE 62 ✓79" on a hit, "✗79" on a miss, a let-go no mark, and none at
FLOOR_MS, where it only repeated the word, review 1798649965); the end row "gap_target_start", "gap_target_end" and "gap_hits". score() adds the three (stats()),
the review's facts the line "gap target 79 > 64 ms (12 hits)" (line()).
"""
from __future__ import annotations

from coach import strafeflowblock, strafeflowlate, strafeflowside
from coach.strafeflowgap import GREEN_MS
from coach.strafeflowself import self_paced
from coach.xhairscore import median

STEP_MS = 15        # under his last median gap, and each step down (plugin TargetStep)
RUN = 5             # hits in a row that step it down (plugin TargetRun)
FLOOR_MS = GREEN_MS  # never under a roll's gap (plugin GapGreenMs)
TEST_TARGET = 47    # the self-test's start: taps (gap ~0) and late taps (~47 ms) hit it, down to FLOOR_MS in its run
FIELDS = ("gap_target", "gap_hit", "said")  # the self-test's row fields for it


def start(rows: list[dict]) -> int | None:
    """The next session's target from the plugin's past `rows`: the last session with a self-paced
    gap, its median gap_ms minus STEP_MS, at least FLOOR_MS. None: no such session."""
    own = [r for r in rows if "result" in r and self_paced(r) and isinstance(r.get("gap_ms"), int)]
    if not own:
        return None
    last = own[-1].get("session")
    m = median([r["gap_ms"] for r in own if r.get("session") == last])
    return max(FLOOR_MS, round(m) - STEP_MS)  # type: ignore[arg-type]


def hit(r: dict) -> bool:
    """A stop judged against its target: a tap whose gap_ms is at most it."""
    g, t = r.get("gap_ms"), r.get("gap_target")
    return isinstance(g, int) and isinstance(t, int) and g <= t


def ladder(first: int, stops: list[dict]) -> list[int]:
    """The target each stop in turn is judged against from `first`, and the target after the last."""
    out, t, run = [first], first, 0
    for r in stops:
        run = run + 1 if hit(r | {"gap_target": t}) else 0
        if run >= RUN:
            t, run = max(FLOOR_MS, t - STEP_MS), 0
        out.append(t)
    return out


def stats(stops: list[dict], end: dict) -> dict:
    """score()'s target fields: the end row's, or without one from the self stops (the end: the
    target after the last of them)."""
    own = [r for r in stops if self_paced(r) and isinstance(r.get("gap_target"), int)]
    first = own[0]["gap_target"] if own else None
    return {"gap_target_start": end.get("gap_target_start", first),
            "gap_target_end": end.get("gap_target_end", ladder(first, own)[-1] if own else None),
            "gap_hits": end.get("gap_hits", sum(hit(r) for r in own) if own else None)} | strafeflowblock.stats([*stops, end])


def line(g: dict) -> str | None:
    """The review's flow line: each run side (coach.strafeflowside), the stops fast enough to shoot
    (coach.strafeflowlate) and the gap target; None: none of them."""
    aim = f"gap target {g['gap_target_start']} > {g['gap_target_end']} ms ({g['gap_hits']} hits)" \
        if g.get("gap_target_start") is not None else None
    return "; ".join(p for p in (strafeflowside.line(g), strafeflowlate.line(g), aim, strafeflowblock.line(g)) if p) or None


def said(r: dict) -> bool:
    """The result line ended with the target, a check on a hit, a cross on a miss; no mark on a let-go
    or at FLOOR_MS."""
    s, t = r.get("said") or "", r.get("gap_target")
    if not isinstance(r.get("gap_ms"), int) or t == FLOOR_MS:
        return "✓" not in s and "✗" not in s
    return s.endswith(f" ✓{t}" if hit(r) else f" ✗{t}")


def test_checks(rs: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's self stops from TEST_TARGET: each judged against the ladder's target, a hit
    when its gap is at most it, the target down STEP_MS after RUN hits in a row (its taps and late
    taps in a row after its let-gos), the result line saying it: taps judged both above FLOOR_MS (marked)
    and at it (no mark). (Its checks get stop rows only.)"""
    own = [r for r in rs if "result" in r and self_paced(r)]
    steps = ladder(TEST_TARGET, own)
    floor = {r.get("gap_target") == FLOOR_MS for r in own if isinstance(r.get("gap_ms"), int)}
    return [("gap target: each self stop judged against the target, down 15 ms after 5 hits in a row",
             bool(own) and [r.get("gap_target") for r in own] == steps[:-1] and floor == {True, False}
             and all(r.get("gap_hit") is hit(r) for r in own)),
            ("gap target: the result line ended with it, a check on a hit, a cross on a miss, none at 32",
             bool(own) and all(said(r) for r in own))]
