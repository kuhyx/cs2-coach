"""The lineups drill's one big sentence (reviews 1797862708 and 1797863474; plugins/NadeDrill/NadeDrill.Big.cs).

kuhy, 2026-12-20: "there should be at most one sentence at all times in ALL DRILLS EVERYWHERE, and the font size
should be MUCH BIGGER, see how trade your mate managed that". The HUD stacked the set's call, the spot, the view,
the score and clock, the suspect, bias and technique lines (about 7 at 11 s). The plugin now runs DrillCore's
BigHud + OneSentence: before a throw "CT Spawn: left click" (a call only its call), a result "MISSED 292",
then its fix in its place; the rest goes to his console. Each throw row says "hud_lines", the most lines the HUD
showed since the row before, and "technique" (the line that left the HUD).

Review 1798458821: "T A Short Smoke From Drum (stand still, left click): left click" said the click twice, at its very
end; he threw the waterfall with the wrong click 3 times in a row and twice forgot a jumpthrow's jump. The sentence is
now the short call and the action, "A Short: left click", and right after a wrong click or no jump the action alone,
"LEFT+RIGHT click"; the whole label is on his console. The row's "throw_line" is that sentence.
"""
from __future__ import annotations

import itertools

from coach import nadelandmark

FIELDS = ("hud_lines", "technique", "throw_line")  # the throw row's fields for it
CLICKS = {"left": "LEFT click", "right": "RIGHT click", "both": "LEFT+RIGHT click"}   # a row's click, as Action names it


def checks(rows: list[dict], every: list[dict] | None = None) -> list[tuple[str, bool]]:
    """`rows`: the self-test's throw rows. The HUD never held more than one line, and it held one. `every`: line_checks."""
    lines = [r.get("hud_lines") for r in rows]
    return [(f"one sentence: the HUD never held more than one line (hud_lines {sorted(set(map(str, lines)))})",
             bool(rows) and all(n in (0, 1) for n in lines) and 1 in lines
             and all("technique" in r for r in rows)),
            *(line_checks(every) + nadelandmark.checks(every) if every is not None else [])]


def after_slip(a: dict, b: dict) -> bool:
    """`b`'s sentence, an action alone, puts right the throw before it, `a`: the same lineup, and another click
    than `a`'s, or its jump."""
    named = b["throw_line"].split(", ")[-1]
    return a.get("label") == b.get("label") and (named in CLICKS.values() and named != CLICKS.get(a.get("click") or "")
                                                 or named == "JUMPTHROW")


def line_checks(every: list[dict]) -> list[tuple[str, bool]]:
    """`every`: all of the self-test's throw rows in order. Its bot right-clicks each jumpthrow lineup (ReleaseAt)."""
    own = [r for r in every if r.get("view") != "call"]
    both = [r for r in own if ": " in (r.get("throw_line") or "")]
    alone = [(a, b) for a, b in itertools.pairwise(every) if b in own and b.get("throw_line") and b not in both]
    longest = max((r["throw_line"] for r in both), key=len, default="")
    return [(f"before a throw the short call and the action, no brackets (longest: {longest!r})",
             bool(both) and all(r.get("throw_line") for r in own) and not any("(" in r["throw_line"] for r in own)),
            (f"right after the wrong click the action alone, never else ({len(alone)} throws: "
             f"{sorted({b['throw_line'] for _, b in alone})})",
             bool(alone) and len(alone) == len(own) - len(both) and all(after_slip(a, b) for a, b in alone))]
