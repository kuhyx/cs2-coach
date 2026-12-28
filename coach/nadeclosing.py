"""A passed lineup's blind retest counts, and the session's end is for those (review 1798457114: 8 new
lineups, every first throw a shown one, so the session scored nothing while he landed 2 of 3 blind
retests of lineups he had passed; its last 45 s went to a new lineup with two passed ones waiting).

The NadeDrill plugin (Closing.cs): a plain retest ("retest_why": "landed_with_marks": no comeback, no
blind lap, not left on the edge) of a lineup passed this session, with OTHERS or more other lineups
thrown since his last throw at it (the row's "others"), is a counted first throw: "first": true,
"retest": false, "promoted": true, so coach.nadescore has it among the tests. With CLOSE_S or less
left (a third of a session under 9 minutes; the row's "closing" and "left_s") a new visit takes a
passed lineup's waiting retest first, with no wait, and a new lineup only when none waits. One with
fewer than OTHERS lineups since is thrown too, and stays a plain retest.
"""
from __future__ import annotations

from collections.abc import Iterator

OTHERS = 2       # the plugin's Tally.Others
CLOSE_S = 180    # the plugin's Tally.CloseS
WHY = "landed_with_marks"
TEST_AT = 120    # the self-test's end starts this many seconds in ("close_at"): a passed lineup's retest waits by then


def _thrown(rows: list[dict]) -> Iterator[tuple[int, dict, bool, int]]:
    """Each throw (its row's index, the row), whether its lineup had passed this session, and how many
    other lineups he threw since his last throw at it."""
    order: list[str] = []
    passed: set[str] = set()
    for i, r in enumerate(rows):
        if "landed" not in r:
            continue
        label = str(r.get("label"))
        yield i, r, label in passed, len(order) - 1 - order.index(label) if label in order else 0
        if r.get("learn_void") or r.get("knife_edge"):   # no throw (LearnVoid.cs, Knife.cs): it comes again
            continue
        order = [x for x in order if x != label] + [label]
        if r.get("passed"):
            passed.add(label)


def due(rows: list[dict]) -> list[int]:
    """The rows (their indexes) the rule counts, whatever they say themselves: a session from before
    it is read the same way."""
    return [i for i, r, passed, others in _thrown(rows)
            if r.get("retest_why") == WHY and r.get("level") == "retest" and passed and others >= OTHERS]


def waiting(rows: list[dict]) -> list[int]:
    """The first throws at a lineup new to this session that came at its end with a passed lineup's
    retest still waiting: none, by the rule."""
    out: list[int] = []
    seen: set[str] = set()
    queued: set[str] = set()   # landed twice in a row with the marks: a retest waits (Retest.cs)
    passed: set[str] = set()
    marks: dict[str, int] = {}
    for i, r, _, _ in _thrown(rows):
        label = str(r.get("label"))
        if label not in seen and r.get("closing") and queued & passed:
            out.append(i)
        seen.add(label)
        if r.get("retest_why"):   # its retest is thrown (or a comeback's rung, or a lap rep)
            queued -= {label} if r.get("retest_why") == WHY else set()
            continue
        marks[label] = marks.get(label, 0) + 1 if r.get("level") == "hints" and r["landed"] else 0
        queued |= {label} if marks[label] == 2 else set()
        passed |= {label} if r.get("passed") else set()
    return out


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's (every row; its end staged TEST_AT s in, after the hot reload)."""
    from coach import nadepromote
    rows = [r for r in reps if "landed" in r]
    up = [i for i, r in enumerate(rows) if r.get("promoted") and r.get("retest_why") == WHY]
    ends = [bool(r.get("closing")) for r in rows]
    left = [r.get("left_s") for r in rows]
    return [("a passed lineup's blind retest with 2 other lineups between was a counted first throw, no other one was",
             bool(up) and up == due(rows) and all(nadepromote.counted(rows[i]) for i in up)),
            ("at the session's end a passed lineup's retest came at once, before any new lineup",
             any(r.get("closing") and r.get("retest_why") == WHY and (r.get("others") or 0) < OTHERS for r in rows)
             and not waiting(rows)),
            ("the time left ran on over the hot reload, the end began once",
             None not in left and left == sorted(left, reverse=True) and ends == sorted(ends) and len(set(ends)) == 2)]


def test_checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The whole self-test's (coach.serverdrills): nadetest's, then these."""
    from coach import nadetest
    return nadetest.test_checks(reps) + checks(reps)
