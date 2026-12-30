"""Counter-strafe flow: the gap between letting go of the run key and the tap (review 1797611987).

The fault is that gap: about 40-90 ms early in the session and over 130 ms by the end, while the HUD
only said ms from the tap. At his own pace (plugins/StrafeFlow/StrafeFlow.Gap.cs) each stop row says
"gap_ms" (the counter key down minus the run key up; negative: the counter key went down first, an
overlap, good; null: no tap, a let_go) and "release_ms" (the run key up to under the limit). A cue
row's gap_ms is the gap between cues: only self-paced rows are read here. The result line's one
number is the gap ("LATE 62"); the streak takes its color (green up to GREEN_MS, yellow up to
YELLOW_MS, red above). score() gives the median gap_ms and release_ms and "gap_trend_ms", the median
gap of each TREND_EVERY self stops in turn, as the end screen and the end row show it, and the late
taps' timing (coach.strafeflowlate).
"""
from __future__ import annotations

from coach import strafeflowblock as block
from coach import strafeflowlate as late
from coach.strafeflowself import ROLL_MS, self_paced
from coach.xhairscore import median

GREEN_MS = ROLL_MS  # a gap up to this: green, a roll (plugin GapGreenMs)
YELLOW_MS = 80    # up to this: yellow, above it red (plugin GapYellowMs)
TREND_EVERY = 10  # as the plugin's end screen
TEST_GAP_MS = 40  # the self-test bot lets go and taps in one tick: its gap is about 0
TEST_LATE_MS = 30  # its late tap (plugin TestLateS 50 ms after the release): a gap over this
FIELDS = ("release_ms", "gap_trend_ms", *late.FIELDS, *block.FIELDS)  # the self-test's row fields for it


def _ints(stops: list[dict], k: str) -> list[int]:
    return [r[k] for r in stops if self_paced(r) and isinstance(r.get(k), int)]


def trend(stops: list[dict]) -> list[int | None]:
    """The median gap of each TREND_EVERY self stops in turn (None: none of them had a tap); an even
    count: the middle two's mean, toward zero, as the plugin's integer division."""
    own = [r for r in stops if self_paced(r)]
    out: list[int | None] = []
    for i in range(0, len(own), TREND_EVERY):
        m = median(_ints(own[i:i + TREND_EVERY], "gap_ms"))
        out.append(None if m is None else int(m))
    return out


def stats(stops: list[dict]) -> dict:
    """score()'s gap fields: the median gap and release, the gap per 10 stops, and the share of
    taps with a gap in red (over YELLOW_MS)."""
    gaps = _ints(stops, "gap_ms")
    return {"gap_ms": median(gaps), "release_ms": median(_ints(stops, "release_ms")), "gap_trend_ms": trend(stops),
            "gap_red_pct": round(100 * sum(g > YELLOW_MS for g in gaps) / len(gaps), 1) if gaps else None} | late.stats(stops)


def test_checks(rs: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's self-paced stops: its bot lets go and taps in one tick (a gap of about 0), its
    late tap comes 50 ms after the release, every third run only lets go (no gap, a release)."""
    own = [r for r in rs if "result" in r and self_paced(r)]

    def gap(r: dict) -> int:
        return g if isinstance(g := r.get("gap_ms"), int) else 10 ** 6

    taps = [r for r in own if r["result"] not in ("let_go", "late_tap")]
    return [("gap: a tap logs its gap to the run key's release, a let-go none and its release",
             bool(taps) and all(abs(gap(r)) <= TEST_GAP_MS for r in taps)
             and all(TEST_LATE_MS <= gap(r) < 10 ** 6 for r in own if r["result"] == "late_tap")
             and all(r.get("gap_ms") is None and isinstance(r.get("release_ms"), int) for r in own if r["result"] == "let_go"))
            ] + late.test_checks(own)
