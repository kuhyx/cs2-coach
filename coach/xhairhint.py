"""The xhair drill's head-height line (idea 1797519772-7; review 1797519772: spot 1 was high in 9
of 12 judged reps and spot 2 low in 5 of 5, and the HUD's "avg ... HIGH" text didn't fix it).

A spot under HINT_PCT % won over its last HINT_LAST reps shows a faint line where the bot's head is
for the first 0.5 s of its next HINT_REPS reps, then fades it out; once OFF_WINS of its last
OFF_LAST are won the line is off at once, and a spot still weak after its hinted reps brings as many
more. Its history before the session counts (the session's "recent"). A test lap shows no line and
uses up none (plugins/XhairReplay/Hint.cs). The row logs "hint".

The self-test stages a weak spot (STAGED: the turned flick spot, played first, lost its last 6).
"""
from __future__ import annotations

from coach.xhairscore import _num, won
from coach.xhairvoid import counted

HINT_LAST = 6       # a spot weak over its last 6 reps ...
HINT_PCT = 30.0     # ... under 30 % won
HINT_REPS = 3       # hinted reps it gets
OFF_LAST = 3        # off once 2 of the last 3 are won
OFF_WINS = 2
STAGED = {1: [False] * HINT_LAST}  # the self-test's starting results per spot: the first one weak


def weak(recent: list[bool]) -> bool:
    return len(recent) >= HINT_LAST and 100 * sum(recent[-HINT_LAST:]) < HINT_PCT * HINT_LAST


def fixed(recent: list[bool]) -> bool:
    return sum(recent[-OFF_LAST:]) >= OFF_WINS


def replay(reps: list[dict], start: dict[int, list[bool]]) -> list[bool]:
    """Each rep row hinted or not by the rule, from the spots' results before (`start`, by spot)."""
    recent = {k: list(v) for k, v in start.items()}
    left = {k: HINT_REPS if weak(v) else 0 for k, v in recent.items()}
    out = []
    for r in reps:
        s = r.get("spot")
        rec = recent.setdefault(s, [])
        n = left.get(s, 0)
        hinted = n > 0 and not _num(r.get("test"))
        out.append(hinted)
        rec.append(won(r))
        n -= hinted
        left[s] = 0 if fixed(rec) else HINT_REPS if n == 0 and weak(rec) else n
    return out


def stage_rows(first: dict | None) -> list[dict]:
    """The history rows that make the self-test's first spot weak (weigh() matches label and
    match_deg)."""
    return [{"label": first["label"], "match_deg": first["match_deg"], "result": "lost"}
            for _ in STAGED[1]] if first else []


def hint_ok(reps: list[dict]) -> bool:
    """The self-test's check: every rep logs "hint", one was hinted, and the rule replayed on the
    rows from STAGED gives exactly the hinted ones (none in a test lap)."""
    rs = [r for r in reps if counted(r)]  # a void rep used no hint
    return any(r.get("hint") is True for r in rs) and [r.get("hint") for r in rs] == replay(rs, STAGED)


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    name = ("a spot under 30 % won over its last 6 shows the head-height line on its next 3 reps, "
            "never in a test lap (row \"hint\", the rule replayed)")
    return [(name, hint_ok(reps))]
