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
"""
from __future__ import annotations

from collections.abc import Callable

SIDES = ("A", "D")
LEAD_GAP = 10        # points of tap_pct between the sides to lead with the weaker
SIDE_MIN = 8         # synced stops a side needs to be compared
LEAD_STOPS = 10      # synced stops judged from the lead side alone (plugin LeadStops)
TEST_LEAD = "D"      # the self-test's lead side: its bot starts on A


def side(stops: list[dict], clean: Callable[[dict], bool], enough: bool) -> dict | None:
    """One run side's synced `stops` scored apart; None without any."""
    n = len(stops)

    def pct(k: int) -> float | None:
        return round(100 * k / n, 1) if enough else None
    return {"synced": n, "tap_pct": pct(sum(clean(r) for r in stops)),
            "let_go_pct": pct(sum(r["result"] == "let_go" for r in stops)),
            "late_tap_pct": pct(sum(r["result"] == "late_tap" for r in stops))} if n else None


def sides(sync: list[dict], clean: Callable[[dict], bool], enough: bool) -> dict:
    """Every run side's score from the synced stops."""
    return {k: side([r for r in sync if r.get("dir") == k], clean, enough) for k in SIDES}


def lead_side(g: dict) -> str | None:
    """The side to lead the next session with from the score `g` of the last: the one whose tap_pct is
    LEAD_GAP points or more under the other's, each side over SIDE_MIN synced stops. None: none."""
    s = g.get("sides") or {}
    if not all(s.get(k) and s[k]["synced"] >= SIDE_MIN and s[k]["tap_pct"] is not None for k in SIDES):
        return None
    a, d = s["A"]["tap_pct"], s["D"]["tap_pct"]
    return "A" if d - a >= LEAD_GAP else "D" if a - d >= LEAD_GAP else None


def last_rows(rows: list[dict]) -> list[dict]:
    """The rows of the last session that played a stop (its rows share one "session")."""
    ids = [r["session"] for r in rows if "result" in r and "session" in r]
    return [r for r in rows if r.get("session") == ids[-1]] if ids else []


def lead_for(rows: list[dict], score: Callable[[list[dict]], dict]) -> str | None:
    """lead_side() of the last session in the plugin's past `rows`."""
    return lead_side(score(last_rows(rows)))


def text(lead: str) -> str:
    """The plugin's words for a lead side (StrafeFlow.Lead.cs LeadText)."""
    return f"{'LEFT' if lead == 'A' else 'RIGHT'} RUNS ONLY: stop with {'D' if lead == 'A' else 'A'}"


def line(g: dict) -> str | None:
    """The coach's report line: each run side's taps and let-gos; None without a side."""
    s = g.get("sides") or {}
    part = [f"{k} runs {v['tap_pct']} % taps, {v['let_go_pct']} % let go, {v['late_tap_pct']} % late ({v['synced']} stops)"
            for k in SIDES if (v := s.get(k)) and v["tap_pct"] is not None]
    return "; ".join(part) or None


def test_checks(rs: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's lead: the bot's first run is on the other side, so it is not judged; its lead
    stops are from TEST_LEAD alone, the row says so, and the later rows are both sides'."""
    own = [r for r in rs if "result" in r and r.get("pace") == "self"]
    lead = [r for r in own if r.get("lead")]
    return [("a run from the other side during the lead was not judged, the HUD's words said so",
             bool(own) and own[0].get("lead_skipped") == 1 and own[-1].get("lead_skipped") == 1),
            ("the lead stops were from the lead side alone, then both sides",
             bool(lead) and all(r.get("dir") == TEST_LEAD for r in lead) and len(lead) < len(own)
             and {r.get("dir") for r in own[len(lead):]} == set(SIDES))]
