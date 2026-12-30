"""Strafe drill: two clicks before a tap-and-click rep (idea 1798650748-2, plugins/StrafeDrill/StrafeDrill.Rhythm.cs).

The tick at the moment he can shoot (coach.strafecue) comes a median 47 ms after his tap: that leaves about 100 ms of a
COUNTER's 150 to hear it and click, faster than people react to a sound. It confirms the timing, it cannot teach it. So in
the pause before a tap rep (coach.strafetaps) the plugin plays that click as a pair, his tap and his shot, LEAD_MS
under the click level (coach.strafelevel) apart, two times, to him alone and with no text, until NEED of his last WINDOW
tap reps were inside the level. The tap rep's row has "rhythm_ms", the ms between the clicks he heard before it, to a
server tick (None: none; the key is missing in older rows). gaps() says what each tap rep should have had: all but a
session's first rep, which no pause comes before.
"""
from __future__ import annotations

import itertools

from coach import strafelate, strafelevel, strafetaps

LEAD_MS = 50               # plugin RhythmLeadMs
WINDOW, NEED = 10, 8       # plugin RhythmWindow, RhythmNeed
TEST_WINDOW, TEST_NEED = 3, 1  # its self-test's
TICK_MS = 16               # a server tick, rounded up: the clicks play on one
CHECK = (f"two clicks before a tap rep: the click level less {LEAD_MS} ms apart, off once {TEST_NEED} of the last "
         f"{TEST_WINDOW} tap reps was inside it")


def tap_ms(r: dict) -> float | None:
    """A tap rep's real tap to its shot (None: none, or a shot on the move)."""
    return r.get("tap_ms") if r.get("moving") is False and (strafetaps.counter(r) or strafelate.real(r)) else None


def gaps(reps: list[dict], level: int = strafelevel.START, window: int = WINDOW, need: int = NEED) -> list[tuple[dict, int | None]]:
    """Each tap rep after the session's first rep, with the gap the pause before it should have had (None: off), from
    the session's first `level`; a main rep's "click_next" moves it."""
    out: list[tuple[dict, int | None]] = []
    last: list[float | None] = []
    for i, r in enumerate(reps):
        if strafetaps.tap(r):
            inside = sum(ms is not None and ms <= level for ms in last[-window:])
            if i:
                out.append((r, level - LEAD_MS if inside < need else None))
            last.append(tap_ms(r))
        level = r.get("click_next") or level
    return out


def played(r: dict, gap: int | None) -> bool:
    """The row's clicks were `gap` apart, to a server tick (None: there were none)."""
    ms = r.get("rhythm_ms")
    return ms is None if gap is None else ms is not None and abs(ms - gap) <= TICK_MS


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's: every tap rep had the clicks exactly when it should, that far apart, in the opening and in the
    blocks that come back; both ways seen, a block's first rep with them too. The e2e's hot reload (tools/peekserver/reload.py)
    cuts the pause after the first rep, so the second may have none."""
    rows = [r for r in reps if "result" in r]
    got = gaps(rows, window=TEST_WINDOW, need=TEST_NEED)
    ok = all("rhythm_ms" in r and (played(r, gap) or i == 0 and r["rhythm_ms"] is None) for i, (r, gap) in enumerate(got))
    came_back = {id(r) for before, r in itertools.pairwise(rows) if strafetaps.back(r) and not strafetaps.tap(before)}
    heard = [r for r, gap in got if gap is not None]
    return [(CHECK, ok and len(heard) < len(got) and any(id(r) in came_back for r in heard)
             and any(not strafetaps.back(r) for r in heard[1:]))]
