"""Counter-strafe flow: each run side scored apart, the weak side first (review 1797611987;
plugins/StrafeFlow/StrafeFlow.Lead.cs).

One overall percent hid which hand-off was weak: runs on A, stopped with D, were let-gos 41.5 % of the
time (22 of 53), runs on D 31.5 % (17 of 54). A stop row's "dir" is its run side ("A" or "D").
faults() (coach.strafeflowsync) adds "sides": {"A": side(), "D": side()}, each over that side's synced
stops: "synced", "tap_pct", "let_go_pct" (result let_go) and "late_tap_pct", None under `least` synced
stops in all (as the session's) unless it ended; a side with no synced stops is None.

lead_side() reads the last session's score: when one side's tap_pct is LEAD_GAP points or more under
the other's (each over at least SIDE_MIN synced stops), session() writes "lead_side": that side and
"lead_stops": LEAD_STOPS into the next session.json. The plugin then judges only runs from that side
for his first LEAD_STOPS synced stops (the HUD's result line says "LEFT RUNS ONLY: stop with D"),
both sides after. Rows of such a session say "lead" (a lead stop) and "lead_skipped" (runs not
judged so far). Only at his own pace (a cue sets its own side).

The tie (review 1797772732: tap_pct 0 on both sides, so the 10-point rule picked none, yet both
let-gos were A runs, 2 of 19 against 0 of 21 on D, and nothing said so): when the tap_pct rule
picks no side, the higher let_go_pct leads, then the longer median gap_ms (his self stops' run key
up to the tap, as an int: the plugin's), for TIE_STOPS synced stops. said() names it, in the report
line and the plugin's end screen ("A runs: 2 let-gos, D runs: 0, start on A"; StrafeFlow.Side.cs,
its end row's "lead_next" and "lead_said").
"""
from __future__ import annotations

from collections.abc import Callable

from coach.xhairscore import median

SIDES = ("A", "D")
LEAD_GAP = 10        # points of tap_pct between the sides to lead with the weaker
SIDE_MIN = 8         # synced stops a side needs to be compared
LEAD_STOPS = 10      # synced stops judged from the lead side alone (plugin LeadStops)
TIE_STOPS = 5        # the same when the tap_pct rule picked none (a let-go or gap tie-break)
FIELDS = ("lead", "lead_skipped", "lead_next", "lead_said")  # the self-test's row fields
TEST_LEAD = "D"      # the self-test's lead side: its bot starts on A


def side(stops: list[dict], clean: Callable[[dict], bool], enough: bool) -> dict | None:
    """One run side's synced `stops` scored apart, the taps and let-gos counted too, and the median
    gap_ms of its self stops (truncated to an int, as the plugin's; None: no gap); None without any."""
    n, taps, gos = len(stops), sum(clean(r) for r in stops), sum(r["result"] == "let_go" for r in stops)
    gap = median([r["gap_ms"] for r in stops if r.get("pace") == "self" and isinstance(r.get("gap_ms"), int)])

    def pct(k: int) -> float | None:
        return round(100 * k / n, 1) if enough else None
    return {"synced": n, "tap_pct": pct(taps), "let_go_pct": pct(gos),
            "late_tap_pct": pct(sum(r["result"] == "late_tap" for r in stops)),
            "taps": taps, "let_gos": gos, "gap_ms": None if gap is None else int(gap)} if n else None


def sides(sync: list[dict], clean: Callable[[dict], bool], enough: bool) -> dict:
    """Every run side's score from the synced stops."""
    return {k: side([r for r in sync if r.get("dir") == k], clean, enough) for k in SIDES}


def lead(g: dict) -> tuple[str, str] | None:
    """The side to lead the next session with from the score `g` of the last, and why ("tap",
    "let_go", "gap"): the one whose tap_pct is LEAD_GAP points or more under the other's, each side
    over SIDE_MIN synced stops; else the one with the higher let_go_pct, else the longer median
    gap_ms. None: none (a side short of stops, or a tie on all three)."""
    s = g.get("sides") or {}
    if not all(s.get(k) and s[k]["synced"] >= SIDE_MIN and s[k]["tap_pct"] is not None for k in SIDES):
        return None
    a, d = s["A"], s["D"]
    if abs(d["tap_pct"] - a["tap_pct"]) >= LEAD_GAP:
        return ("A" if d["tap_pct"] > a["tap_pct"] else "D"), "tap"
    if a["let_go_pct"] != d["let_go_pct"]:
        return ("A" if a["let_go_pct"] > d["let_go_pct"] else "D"), "let_go"
    if None not in (a["gap_ms"], d["gap_ms"]) and a["gap_ms"] != d["gap_ms"]:
        return ("A" if a["gap_ms"] > d["gap_ms"] else "D"), "gap"
    return None


def lead_side(g: dict) -> str | None:
    """lead()'s side alone."""
    return (lead(g) or (None,))[0]


def said(g: dict) -> str | None:
    """The words that name the lead side and why (the plugin's NextSaid): 'A runs: 2 let-gos, D runs:
    0, start on A'; a tap lead in taps of synced stops, a gap lead in ms. None: no lead."""
    if (got := lead(g)) is None:
        return None
    k, why = got
    o = "D" if k == "A" else "A"
    w, v = g["sides"][k], g["sides"][o]
    if why == "tap":
        return f"{k} runs: {w['taps']} of {w['synced']} tapped, {o} runs: {v['taps']} of {v['synced']}, start on {k}"
    if why == "let_go":
        return f"{k} runs: {w['let_gos']} let-go{'' if w['let_gos'] == 1 else 's'}, {o} runs: {v['let_gos']}, start on {k}"
    return f"{k} runs: gap {w['gap_ms']} ms, {o} runs: {v['gap_ms']} ms, start on {k}"


def last_rows(rows: list[dict]) -> list[dict]:
    """The rows of the last session that played a stop (its rows share one "session")."""
    ids = [r["session"] for r in rows if "result" in r and "session" in r]
    return [r for r in rows if r.get("session") == ids[-1]] if ids else []


def lead_for(rows: list[dict], score: Callable[[list[dict]], dict]) -> tuple[str | None, int]:
    """lead() of the last session in the plugin's past `rows`: its side (None: none) and its stops
    (LEAD_STOPS on taps, TIE_STOPS on a tie-break)."""
    got = lead(score(last_rows(rows)))
    return (got[0], LEAD_STOPS if got[1] == "tap" else TIE_STOPS) if got else (None, LEAD_STOPS)


def text(lead: str) -> str:
    """The plugin's words for a lead side (StrafeFlow.Lead.cs LeadText)."""
    return f"{'LEFT' if lead == 'A' else 'RIGHT'} RUNS ONLY: stop with {'D' if lead == 'A' else 'A'}"


def line(g: dict) -> str | None:
    """The coach's report line: each run side's taps and let-gos, then said(); None without a side."""
    s = g.get("sides") or {}
    part = [f"{k} runs {v['tap_pct']} % taps, {v['let_go_pct']} % let go, {v['late_tap_pct']} % late ({v['synced']} stops)"
            for k in SIDES if (v := s.get(k)) and v["tap_pct"] is not None]
    return "; ".join(part + [x for x in (said(g),) if x]) or None


def test_checks(rs: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's lead: the bot's first run is on the other side, so it is not judged; its lead
    stops are from TEST_LEAD alone, the row says so, and the later rows are both sides'. Each self row's
    "lead_next" and "lead_said" are the coach's (nexts())."""
    own = [r for r in rs if "result" in r and r.get("pace") == "self"]
    lead = [r for r in own if r.get("lead")]
    return [("a run from the other side during the lead was not judged, the HUD's words said so",
             bool(own) and own[0].get("lead_skipped") == 1 and own[-1].get("lead_skipped") == 1),
            ("the lead stops were from the lead side alone, then both sides",
             bool(lead) and all(r.get("dir") == TEST_LEAD for r in lead) and len(lead) < len(own)
             and {r.get("dir") for r in own[len(lead):]} == set(SIDES)),
            ("each self stop named the coach's side to start the next session on, and its words",
             bool(own) and all(nexts(rs, r) for r in own))]


def nexts(rs: list[dict], r: dict) -> bool:
    """The self row `r` of the rows `rs` says the side and words the coach scores from the stops up to
    it, as if the session ended there."""
    from coach import strafeflow
    g = strafeflow.score(rs[:rs.index(r) + 1] + [{"event": "complete"}])
    return r.get("lead_next") == lead_side(g) and r.get("lead_said") == said(g)
