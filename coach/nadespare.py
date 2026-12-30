"""A lineups session fills its block (review 1797711069: the first flash session ended "complete" at
303 s of a 20-minute block, 6 minutes credited, 14 left open, because its plan held only 4 new
spots).

A real session (not `every`) gets "spares": the next SPARES lineups coach.nadeplan.plan() would
take new, of the techniques unlocked (coach.nadetech), none already in the session, each "plan":
"spare", and "fill": true. The NadeDrill plugin (Spare.cs): with every spot done and more than
Spare.MinLeftS left, it appends the spares (an {"event": "spares"} row) instead of ending
"complete"; once they are used up, a blind lap of the spots passed this session (all of them if
none passed), one throw each, as retests: "retest": true, "retest_why": "lap", counted in no score
and no stage. The lap goes round again until the clock ends the session, "timeup". The smokes
drill has no spares: the laps are of its five (coach.nadefive).
"""
from __future__ import annotations

from pathlib import Path

from coach import nadedrill, nadefive, skipped

SPARES = 4   # lineups held back for a session that runs out of spots
LAP = "lap"  # a blind lap's rows' "retest_why" (NadeDrill Tally.LapWhy)


def spares(ss: list[dict], rows: list[dict], pick: list[dict], n: int = SPARES, up: int = 0) -> list[dict]:
    """Up to `n` never-thrown lineups of `ss` plan() would take next, none of `pick` (`up`: plan()'s)."""
    from coach import nadeplan, nadesuspect   # both import nadedrill, as this does
    have = {x["label"] for x in pick}
    more = nadeplan.plan(ss, rows, size=len(ss), new=len(ss), up=up)
    out = [x | {"plan": "spare"} for x in more if x["plan"] == "new" and x["label"] not in have][:n]
    return nadesuspect.mark(out, rows)


def extra(mp: str, body: dict, folder: Path = nadedrill.OUT, only: tuple[str, ...] | None = None,
          more_maps: bool = False) -> dict:
    """The session body's "spares" and "fill" (its "plan" counts them too); none: the next
    technique's, else why none (coach.nadenospare: `more_maps`, another map is left today); "mastered",
    how far he is on the map (coach.nadefocus)."""
    from coach import nadefocus, nadenospare, nadeplan
    ss = [s for s in skipped.read("NadeDrill", mp, nadedrill.spot_file(mp, folder)) if not only or s.get("nade") in only]
    rows, pick = nadeplan.past_rows(mp), body.get("spots") or []
    sp = spares(ss, rows, pick)
    rest = spares(ss, rows, pick + sp, len(ss))   # more of the unlocked technique: not a preview
    pv = nadenospare.ahead(ss, rows, pick + sp + rest)   # laps that cannot count: these next (Preview.cs)
    if nadefive.smokes(ss):
        sp, pv, w = nadefive.extra(sp, pv)
    else:
        sp, pv = (sp, pv) if sp else (pv, [])
        w = nadenospare.why(sp, more_maps)
    plan = {**(body.get("plan") or {}), "spares": len(sp), "previews": len(pv),
            "mastered": (far := nadefocus.line(mp, ss, rows))} \
        | ({"why": w, "spares_why": w, "left": nadenospare.left(ss, rows, pick)} if w else {})
    return {"spares": sp, "previews": pv, "more_maps": more_maps, "fill": True, "mastered": far, "plan": plan} | ({"spares_why": w} if w else {})


def lap_only(reps: list[dict]) -> bool:
    """"retest_why": "lap" only on the blind-lap reps (16ccd34 labelled every retest after the first lap):
    none before the first lap event, and no more after each lap event than its "n" before the next."""
    marks = [i for i, r in enumerate(reps) if r.get("event") == "lap"]
    said = [i for i, r in enumerate(reps) if r.get("retest_why") == LAP]
    ends = [*marks[1:], len(reps)]
    return all(marks and i > marks[0] for i in said) and all(
        sum(a < i < b for i in said) <= reps[a].get("n", 0) for a, b in zip(marks, ends))


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's (every row; "fill_laps" 2, no spares): its spots done, a blind lap of the
    passed ones (the first lap's reps: one each, retest_why lap; the lineups moved up a stage are
    counted first throws instead, coach.nadepromote), then "complete"; coach.nadenospare's and coach.nadefocus' too."""
    from coach import nadefocus, nadenospare, nadenudge, nadepromote, naderefind, nadestartoff, nadeturn, nadeweak
    laps = [i for i, r in enumerate(reps) if r.get("event") == "lap"]
    after = [r for r in reps[laps[0] + 1:laps[1] if len(laps) > 1 else None] if "landed" in r] if laps else []
    passed = {r.get("label") for r in reps[:laps[0]] if r.get("passed")} if laps else set()
    passed |= {r.get("label") for r in after if r.get("pair_call")}   # a wrong call's pair, passed or not (coach.nadewrongcall)
    passed |= nadeweak.lapped(reps[:laps[0]], passed) if laps else set()   # left on the edge: coach.nadeweak
    return [("every spot done, a blind lap of the passed ones came instead of the end: one rep each, retest_why lap",
             bool(laps) and reps[laps[0]].get("n") == len(passed) > 0 and len(after) == len(passed)
             and {r.get("label") for r in after} == passed
             and all(r.get("retest_why") == LAP and not r.get("first") and r.get("view") == ("call" if r.get("pair_call") else "blind")
                     if r.get("retest") else nadepromote.counted(r) or nadeweak.counted(r) for r in after)
             and lap_only(reps)), *nadenospare.checks(reps), *nadefocus.checks(reps), *nadepromote.checks(reps),
            *nadeweak.checks(reps), *nadeturn.checks(reps), *nadenudge.checks(reps),
            *naderefind.checks(reps), *nadestartoff.checks(reps)]
