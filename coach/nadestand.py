"""The lineups drill's feet at the release (NadeDrill StandOff.cs; review 1797770120: a call miss
with his aim inside the landed range said only "height OK · side OK"). A standing or crouching
lineup's why names his feet over 8 u off the spot from his view, "STOOD 38 u LEFT / 20 u BACK of
the spot ring" (in place of "spot 38 off"), and a call shows it on a miss. Every throw's row logs
"stand_off" [dx, dy] (his feet less the lineup's pos); a miss (not another lineup's) over RING u
off gives that lineup's next try the blue rings of the spot back, "stand_ring" true on its row.

The self-test moves the bot TEST_LEFT u to the left before the release of coach.nadehelp's NEAR
copy's first throw (its exact throw misses near anyway), so its why names it and its next try (the
aim for 1 s, a "nudge" with no rings of its own) has the rings back.
"""
from __future__ import annotations

import math
import re

from coach.nadehelp import NEAR

RING, TEST_LEFT = 16.0, 40.0   # the plugin's StandOff.Ring, TestLeft (its Say: 8 u)
SAID = re.compile(r"STOOD (39|40|41) u LEFT of the spot ring")   # under 4 u along his view: not named


def off(r: dict) -> float | None:
    """How far his feet were off the spot at the release (None: not logged)."""
    s = r.get("stand_off")
    return math.hypot(*s) if isinstance(s, list) and len(s) == 2 else None


def far(r: dict) -> bool:
    """A miss whose next try gets the rings back (StandOff.cs Stood; the rows have no move: any lineup)."""
    return r.get("landed") is False and not r.get("wrong_lineup") and (off(r) or 0.0) > RING


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """`rows`: the self-test's throw rows (with "landed", a promoted one too), in order; and coach.nadeedgestood's."""
    from coach import nadeedgestood, nadefragile  # they import this module
    staged = [i for i, r in enumerate(rows) if str(r.get("label")).endswith(NEAR) and r.get("how") != "stuck"]
    first = rows[staged[0]] if staged else {}
    after = next((r for r in rows[staged[0] + 1:] if r.get("label") == first.get("label")), {}) if staged else {}
    last: dict[str, dict] = {}
    rung = True
    for r in rows:
        prev = last.get(str(r.get("label")))
        rung = rung and (r.get("stand_ring") is not True or prev is not None and far(prev))
        last[str(r.get("label"))] = r
    thrown = [r for r in rows if r.get("how") != "stuck" and r.get("land")]
    return [(f"a miss {TEST_LEFT:.0f} u left of the spot said so (\"STOOD 40 u LEFT of the spot ring\"), stand_off on its row",
             bool(SAID.search(str(first.get("why")))) and abs((off(first) or 0.0) - TEST_LEFT) < 2.0),
            ("its next try had the blue rings back (stand_ring), no try did after a miss near the spot",
             after.get("stand_ring") is True and rung),
            ("every throw logged where his feet were against the spot (stand_off [dx, dy])",
             bool(thrown) and all(off(r) is not None for r in thrown)), *nadeedgestood.checks(rows), *nadefragile.checks(rows)]
