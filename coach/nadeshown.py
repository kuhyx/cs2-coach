"""After a missed throw from the exact angles the marks come next, not a blind try (NadeDrill ShownMiss.cs,
review 1798456040: four new lineups missed their first shown throw, the blind try after it missed 4 of 4).

A shown miss at "blind" puts the next try on the marks (level and view "hints"); a shown landing still leads
to the blind try. A void learn throw (coach.nadelearnvoid) is thrown again on the exact angles, the one after
its repeats goes on like any shown throw. The self-test's NEVER and SELF copies miss their first shown throw.
"""
from __future__ import annotations


def after(rows: list[dict]) -> list[tuple[dict, dict]]:
    """Each shown throw at "blind" (no retest) with the same lineup's next throw, the void repeats left out."""
    return [(a, b) for a, b in zip(rows, rows[1:]) if a.get("shown") and a.get("level") == "blind" and not a.get("retest")
            and b.get("label") == a.get("label") and not b.get("retest") and not (a.get("learn_void") and b.get("shown"))]


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """`rows`: the self-test's throw rows (with "landed"), in order."""
    missed = [b for a, b in after(rows) if not a.get("landed")]
    landed = [b for a, b in after(rows) if a.get("landed")]
    return [(f"a missed throw from the exact angles was followed by the marks, not a blind try ({len(missed)} missed)",
             bool(missed) and all(b.get("level") == b.get("view") == "hints" and not b.get("shown") for b in missed)),
            (f"a landed one was still followed by the blind try ({len(landed)} landed)",
             bool(landed) and all(b.get("level") == b.get("view") == "blind" and not b.get("shown") for b in landed))]
