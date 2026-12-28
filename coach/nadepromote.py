"""A lineup that passes moves up a stage in the same session, so the blind laps count (review
1797759620: all 119 lap reps of the flash session were blind retests of lineups passed at "learn":
none counted, none served as a call, "first throws 0/5 needed" for 16 minutes while he landed 111
of 119, the 5-of-5 gate out of reach).

The NadeDrill plugin (Promote.cs): a lineup passed at "learn" goes to "aim", one passed at "aim"
to "call" (this session only; a "stage" no plan gave it). Its next blind-lap rep is a counted
first throw: "first": true, "retest": false, "promoted": true, "retest_why": "lap", one throw,
never "passed", and it adds to the score's tests (coach.nadescore). At "aim" a land moves it to
"call" (the lap after serves it from spawn: "view": "call", "stage": "call"); at "call" a miss
moves it back to "aim", as coach.nadeplan.stage() does from the same rows (it reads a promoted
row as the counted first throw it is). Nothing new on the HUD: its instruction line says "BLIND"
or "CALL: go there" where a retest said "RETEST: blind". A passed lineup's plain retest with 2 other
lineups between counts the same way, "retest_why": "landed_with_marks" (coach.nadeclosing).
"""
from __future__ import annotations


def counted(r: dict) -> bool:
    """A promoted rep as the plugin writes it: a first throw at aim or call, no retest, no pass."""
    stage = r.get("stage")
    return bool(r.get("promoted") and r.get("first") and not r.get("retest") and not r.get("shown") and not r.get("passed")
                and r.get("level") == "retest" and r.get("retest_why") in ("lap", "edge", "landed_with_marks")
                and r.get("view") == ("call" if stage == "call" or r.get("pair_call") else "blind") and stage in ("aim", "call"))


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's rows: the lap reps of lineups passed at learn or aim are counted first
    throws (the others, already at "call", retests); a promoted aim rep that landed is served as a
    call in the next lap that has it."""
    from coach import nadeweak   # its lap reps and healed retests: not promoted
    weak = nadeweak.flagged(reps)
    lap = [i for i, r in enumerate(reps) if r.get("retest_why") == "lap" and "landed" in r]
    up = [i for i in lap if reps[i].get("promoted")]
    aimed = {reps[i].get("label") for i in up if reps[i].get("stage") == "aim" and reps[i].get("landed")}
    later = {reps[i].get("label") for i in up if reps[i].get("stage") == "call" and any(
        reps[j].get("label") == reps[i].get("label") and reps[j].get("stage") == "aim" for j in up if j < i)}
    return [("passed lineups moved up a stage: their lap reps are counted first throws, a landed aim rep comes back as a call",
             bool(up) and all(counted(reps[i]) for i in up) and all(r.get("promoted") or r.get("stage") == "call" or r.get("pair_call") or r.get("label") in weak
                                                                      for r in (reps[i] for i in lap))
             and later <= aimed and bool(later))]
