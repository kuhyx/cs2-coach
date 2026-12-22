"""The same edge twice on a call: the next call gets a 1 s aim nudge (review 1797770120: Top Mid's 4
of 4 call reps landed 90.8-92.4 u off, each "aim 5.5° more RIGHT", while his blind reps on the spot
were 7-10 u; coach.nadeweak never flagged it, Top Mid had 4 centred landings).

The NadeDrill plugin (CallNudge.cs): a lineup's call reps (rows with "landed", view "call", not
shown) since its last call rep that was no edge landing or a nudge; when the last two are edge
landings whose [dpitch, dyaw] are within NEAR_DEG of each other and their mean names a fix (past
coach.nadeedge's MIN), its next call rep is a nudge: at the spot the aim cross shows for 1 s and the
one sentence is line()'s, "Your call picture is 5.5° LEFT of the book". The row: "call_nudge" (that
sentence or None), "nudged" (he reached the spot). The self-test stages TEST, a copy of the first
spot at "call", with staged() rows in taught.jsonl: two edge calls 5.5° left (Top Mid's), so its
first call rep is a nudge; the bot is put on the spot and throws exact.
"""
from __future__ import annotations

NEAR_DEG = 1.0               # CallNudge.NearDeg
MIN = 0.5                    # Edge.Min
TEST = " (call nudge)"       # CallNudge.Test
AIM = (0.4, 5.5)             # the staged edge calls' [dpitch, dyaw] (review 1797770120's Top Mid)
LINE = "Your call picture is 5.5° LEFT of the book"


def stage(first: dict) -> dict:
    """TEST: the first spot's copy at "call", in no set."""
    return {k: v for k, v in first.items() if k not in ("set", "recall", "recall_n")} | {"label": first["label"] + TEST, "stage": "call"}


def staged(mp: str, label: str) -> list[dict]:
    """Two earlier edge calls of `label` on `mp` with the same aim: taught.jsonl rows."""
    return [{"label": label, "map": mp, "session": "e2e-earlier", "view": "call", "shown": False, "landed": True,
             "grade": "edge", "dist": 92.4, "dpitch": AIM[0], "dyaw": AIM[1]}] * 2


def line(run: list[tuple[float, float]]) -> str | None:
    """The sentence from the run's last two aims (None: no nudge)."""
    if len(run) < 2:
        return None
    (p1, y1), (p2, y2) = run[-2:]
    if ((p1 - p2) ** 2 + (y1 - y2) ** 2) ** 0.5 > NEAR_DEG + 1e-9:
        return None
    p, y = (p1 + p2) / 2, (y1 + y2) / 2
    k, v = (1, y) if abs(y) > abs(p) else (0, p)
    if abs(v) <= MIN:
        return None
    side = ("LEFT of" if v > 0 else "RIGHT of") if k == 1 else ("BELOW" if v > 0 else "ABOVE")
    return f"Your call picture is {abs(v):.1f}° {side} the book"


def call(r: dict) -> bool:
    return isinstance(r, dict) and "landed" in r and r.get("view") == "call" and not r.get("shown")


def expected(reps: list[dict], before: list[dict] = ()) -> list[str | None]:
    """Each throw row of `reps` (with "landed"): its "call_nudge" by the call rows of `before`
    (staged) and of `reps` before it."""
    runs: dict[str, list] = {}
    out = []
    for i, r in enumerate([*before, *reps]):
        if not isinstance(r, dict) or "landed" not in r:
            continue
        run = runs.setdefault(str(r.get("label")), [])
        want = line(run) if call(r) else None
        if i >= len(before):
            out.append(want)
        if call(r):
            p, y = r.get("dpitch"), r.get("dyaw")
            aim = (p, y) if isinstance(p, (int, float)) and isinstance(y, (int, float)) else None
            if r.get("call_nudge") or not r.get("landed") or r.get("grade") != "edge" or aim is None:
                run.clear()
            else:
                run.append(aim)
    return out


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's rows: TEST's first call rep was the nudge, he reached the spot; every row's
    call_nudge as the rows (and TEST's staged ones) give it, nudged only on a nudge."""
    rows = [r for r in reps if isinstance(r, dict) and "landed" in r]
    own = [r for r in rows if call(r) and str(r.get("label")).endswith(TEST)]
    before = staged("", str(own[0]["label"])) if own else []
    return [("a lineup whose last 2 call reps landed on the edge with the same aim (within 1°): its next call rep was a nudge, "
             f"\"{LINE}\" (call_nudge), the cross shown at the spot (nudged); the rep after it a plain call",
             bool(own) and own[0].get("call_nudge") == LINE and own[0].get("nudged") is True
             and all(r.get("call_nudge") is None for r in own[1:])
             and [r.get("call_nudge") for r in rows] == expected(rows, before)
             and all(r.get("call_nudge") or not r.get("nudged") for r in rows))]
