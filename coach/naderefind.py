"""After a sideways blind miss he finds the aim again without the mark (review 1798457114; the plugin's
Refind.cs): a lineup's test or retest that missed with its height under HEIGHT degrees and SIDE or more
to a side arms it, as does any blind miss at a wrong aim he released at before (coach.nadesameaim), and the second 3-second throw of its next ladder turns his view TURN degrees to the
side he missed on when the cross fades ("refind": true on the row; "refind_due" with no "refind": armed,
but he threw before the cross faded). Let go within EARLY_S of the turn, still turned: a row {"event":
"refind_early"}, no throw of his, the same try again. The turn is DrillCore's View.Set (coach.nadeplaced):
"refind_sent" is the view change queued for his client on its tick (null: none), "refind_off" his eye 0.1 s
on, both [pitch, yaw] off the lineup, "refind_body" his body's pitch then (0: upright, null: not read).

evidence() is the review's comparison, never on his screen: after each such miss the lineup's next blind
test, its sideways error (|dyaw|, landed or not) with a refind thrown in between and without one.

The self-test stages two copies of the first spot, LEFT and RIGHT, each with an earlier test missed MISS
degrees to its side (staged(), rows of taught.jsonl). The bot misses each one's first blind throw, then
throws exact: the exact angles, 2 with the marks, 2 for 3 s (nadetries: 6 throws), the second a refind;
LEFT's first is faked let go too early. The test holds the bot's eye until the read, so "refind_off" is the
test's own: what the bot proves is the change queued and the body.
"""
from __future__ import annotations

from coach import nadeplaced, nadesameaim

HEIGHT, SIDE, TURN = 3.0, 3.0, 30.0
LEVELS = ("test", "retest")
EARLY_S = 0.4                                         # Refind.EarlyS
END, LEFT, RIGHT = " refind)", " (left refind)", " (right refind)"   # Refind.Test: the copies' labels end so
MISS = (0.8, 5.6)                                     # the staged miss's [dpitch, |dyaw|] (Moto's second test)
BOT = (0.0, 20.0)                                     # the bot's missed aim (TestOffDeg): LEFT's older staged miss


def test(r: dict) -> bool:
    """A blind test or retest of his own aim: thrown, not shown, rushed, suspect or another lineup's."""
    return (r.get("view") == "blind" and r.get("level") in LEVELS and "landed" in r and r.get("how") != "stuck"
            and not any(r.get(k) for k in ("shown", "rush", "suspect", "wrong_lineup"))
            and all(isinstance(r.get(k), (int, float)) for k in ("dpitch", "dyaw")))


def side(r: dict) -> int:
    """1: this test missed to the left (dyaw > 0), -1: to the right, 0: landed or missed another way."""
    if not test(r) or r["landed"] or abs(r["dpitch"]) >= HEIGHT or abs(r["dyaw"]) < SIDE:
        return 0
    return 1 if r["dyaw"] > 0 else -1


def _turn_side(r: dict) -> int:
    """SameAim.Side: the yaw's sign, left when there is none."""
    return -1 if r["dyaw"] < 0 else 1


def pairs(rows: list[dict]) -> list[dict]:
    """Each arming miss with its lineup's next blind test: the sideways errors before and after, and the refind between."""
    out, open_ = [], {}
    for r, same in zip(rows, nadesameaim.flags(rows)):
        key = (r.get("map"), r.get("label"))
        if key in open_ and r.get("refind") is True:
            open_[key]["refind"] = True
        if test(r) and (was := open_.pop(key, None)) is not None:
            out.append({**was, "after": r["dyaw"], "landed": bool(r["landed"])})
        if same or side(r):
            open_[key] = {"label": r.get("label"), "before": r["dyaw"], "refind": False}
    return out


def _sum(ps: list[dict]) -> dict:
    """How many, the mean |dyaw| before and after, and how many of the next tests landed."""
    mean = (lambda k: round(sum(abs(p[k]) for p in ps) / len(ps), 1)) if ps else (lambda k: None)
    return {"n": len(ps), "before": mean("before"), "after": mean("after"), "landed": sum(p["landed"] for p in ps)}


def evidence(rows: list[dict]) -> dict:
    """The review's "refind": the next blind test's sideways error with and without one."""
    ps = pairs([r for r in rows if isinstance(r, dict)])
    return {"refind": {"with": _sum([p for p in ps if p["refind"]]), "without": _sum([p for p in ps if not p["refind"]]),
                       "thrown_before_the_fade": sum(r.get("refind_due") is True and not r.get("refind") for r in rows if isinstance(r, dict)),
                       "tests": ps, "sign": "degrees sideways at the release, + he aimed left, - right"}}


def stage(ss: list[dict]) -> list[dict]:
    """LEFT and RIGHT: copies of the first spot, in no set."""
    first = {k: v for k, v in ss[0].items() if k not in ("set", "recall", "recall_n")} if ss else {}
    return [first | {"label": first["label"] + end, "stage": "aim"} for end in (LEFT, RIGHT) if first]


def staged(mp: str, ss: list[dict]) -> list[dict]:
    """The copies' earlier rows in taught.jsonl: landed once, then a blind test missed to the copy's side;
    LEFT's has a miss at the bot's own wrong aim before that one, so the bot's first miss is the same again."""
    old = {"map": mp, "session": "e2e-earlier"}
    miss = {"view": "blind", "level": "test", "landed": False}
    return [old | {"label": s["label"]} | r for s in stage(ss) for r in (
        {"landed": True},
        *([miss | {"dpitch": BOT[0], "dyaw": BOT[1]}] if s["label"].endswith(LEFT) else []),
        miss | {"dpitch": MISS[0], "dyaw": MISS[1] if s["label"].endswith(LEFT) else -MISS[1]})]


def armed(rows: list[dict], before: list[dict] = ()) -> list[int]:
    """Each throw row of `rows`: the side its lineup was armed on (0: none) by the blind throws before it."""
    sides, out = {}, []
    every = [*before, *rows]
    for i, (r, same) in enumerate(zip(every, nadesameaim.flags(every))):
        if i >= len(before):
            out.append(sides.get(r.get("label"), 0))
        if same:
            sides[r.get("label")] = _turn_side(r)
        elif r.get("view") == "blind" and r.get("landed") and not r.get("shown") and not r.get("suspect"):
            sides[r.get("label")] = 0
        elif test(r):
            sides[r.get("label")] = side(r)
    return out


def _turned(r: dict, to: int) -> bool:
    """A refind as it should be: his view turned to that side at his own height, that change sent to his client, his
    body upright, no drift, the place's view set once, one sentence."""
    off, sent, body = r.get("refind_off"), r.get("refind_sent"), r.get("refind_body")
    return (r.get("refind") is True and r.get("refind_due") is True and r.get("view") == r.get("level") == "fade"
            and bool(off) and abs(off[1] - to * TURN) <= 1
            and bool(sent) and abs(sent[1] - to * TURN) <= 0.1 and abs(sent[0] - off[0]) <= 1
            and body is not None and abs(body) <= nadeplaced.BODY_DEG
            and r.get("drift") is None and (r.get("placed") or {}).get("sets") == 1 and r.get("hud_lines") == 1)


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's rows: each copy's second 3-second throw, and no other throw, was a refind to its side."""
    rows = [r for r in reps if isinstance(r, dict) and "landed" in r]
    early = [r for r in reps if isinstance(r, dict) and r.get("event") == "refind_early"]
    of = {end: [r for r in rows if str(r.get("label")).endswith(end)] for end in (LEFT, RIGHT)}
    fades = {end: [r for r in rs if r.get("view") == "fade"] for end, rs in of.items()}
    first = {end: next((r for r in rs if r.get("view") == "blind"), {}) for end, rs in of.items()}
    before = [r for end, rs in of.items() if rs for r in staged("", [{"label": str(rs[0]["label"])[:-len(end)]}])]
    same = nadesameaim.flags([*before, *rows])[len(before):]
    return [("after a blind test missed 5.6° to a side, the second 3-second throw turned his view 30° to that side (left +, right -) "
             "as the cross faded, that change sent to his client, his body upright, one sentence, no mouse drift; the first one did not",
             all(len(fs) == 2 and fs[0].get("landed") is True and not fs[0].get("refind") and not fs[0].get("refind_due")
                 and _turned(fs[1], 1 if end == LEFT else -1) for end, fs in fades.items())),
            ("no throw was a refind without such a miss before it",
             bool(rows) and all("refind" in r for r in rows if r.get("how") != "stuck")
             and all(a for r, a in zip(rows, armed(rows, before)) if r.get("refind") or r.get("refind_due"))),
            ("a throw let go as his view turned was no throw of his: no score, the same try again",
             len(early) == 1 and str(early[0].get("label")).endswith(LEFT) and early[0].get("after_s", 9) < EARLY_S),
            (f"a blind miss within {nadesameaim.WITHIN:g}° of an earlier one's wrong aim said so (same_aim), no other throw did",
             first[LEFT].get("same_aim") is True and first[RIGHT].get("same_aim") is False
             and all(bool(r.get("same_aim")) == s for r, s in zip(rows, same))),
            ("the turned view was no view fault of the drill",
             all(of.values()) and not any(str(r.get("label")).endswith(END) for r in nadeplaced.faults(reps)))]
