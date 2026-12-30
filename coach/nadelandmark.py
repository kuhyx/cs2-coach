"""His own landmark for a lineup (review 1798454969; plugins/NadeDrill/Landmark.cs).

Blind first throws were 0 of 5 while later blind throws on the same lineups were 13 of 14, and the book has no words to
hold on to. "!mark <words>" in chat saves his, and on a throw with marks on screen the big sentence is "Words: action";
the picture after a counted miss says it too. A blind throw or a call never does. The throw row says "mark" (the
landmark in its sentence) and "mark_pictured" (on the picture before it). In the self-test the bot names each lineup.
"""
from __future__ import annotations

FIELDS = ("mark", "mark_pictured")
TEST_MARK = "E2e antenna tip"   # Landmark.cs TestMarkWords, its first letter raised
WITH_MARKS = ("learn", "hints", "fade", "nudge")


def checks(every: list[dict]) -> list[tuple[str, bool]]:
    """`every`: all of the self-test's throw rows."""
    named = [r for r in every if r.get("mark") == TEST_MARK]
    hidden = [r for r in every if r.get("view") not in WITH_MARKS]
    return [(f"'!mark' in chat names the lineup on a throw with marks ({len(named)} throws)",
             bool(named) and all(r.get("view") in WITH_MARKS
                                 and str(r.get("throw_line")).startswith(TEST_MARK + ": ") for r in named)),
            ("his landmark never on a blind throw or a call",
             bool(hidden) and not any(r.get("mark") or TEST_MARK in str(r.get("throw_line")) for r in hidden)),
            ("the picture after a counted miss shows his landmark",
             any(r.get("mark_pictured") == TEST_MARK for r in every))]
