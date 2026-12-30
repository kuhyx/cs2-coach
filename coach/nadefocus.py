"""The smokes drill stays on one map until it is mastered (kuhy, 2026-12-28, review 1798458821: "first let mem aster
ONE map (like dust 2) ONCE i master it lets move to another one", after "there is too much context switcinhg on smoke
lineups"). coach.launch's rotation picked the map again for every session, so a day of blocks changed map by design:
that day's five sessions were Dust2, Dust2, Mirage, Inferno, Dust2.

A drill whose plan has launch "focus" (drills/drill/smokes.json: "de_dust2") plays that map (now(), for
coach.launch._pick) while a lineup begun there is not mastered (nadeplan.MASTERED: 2 calls landed on the first throw),
every block of the day; then the next map in its list, round again; every map mastered: the rotation as before. The
focus is worked out from his rows each time, nothing is written back. With a focus coach.refill avoids no map and says
no other is left ("more_maps" false), so a session that runs out of lineups fills from the same map: the next
technique's, then blind laps (coach.nadenospare).

How far he is, "Dust2: 3 of 11 mastered" (line()), is the session's "mastered": NadeDrill (Focus.cs) says it once in
his console, never on the HUD, and logs one {"event": "mastered", "line"} row; the review reads it in the "plan".
"""
from __future__ import annotations

from coach import nadedrill, nadefresh, nadeplan, nadesuspect, serverdrills, skipped

STAGED = "Test map: 1 of 2 mastered"   # the self-test's line


def tally(ss: list[dict], rows: list[dict]) -> tuple[int, int]:
    """(mastered, under way) of the map's lineups `ss`: thrown before, as plan() serves them (none held back). A lineup
    whose target is suspect is in neither: its throws never count, so the map could never be mastered."""
    got = [s["plan"] for s in nadeplan.plan(ss, rows, size=len(ss), new=len(ss)) if not nadesuspect.suspect(s, rows)]
    return got.count("review"), got.count("review") + got.count("going")


def line(mp: str, ss: list[dict], rows: list[dict]) -> str:
    """"Dust2: 3 of 11 mastered"."""
    return "{}: {} of {} mastered".format(mp.removeprefix("de_").title(), *tally(ss, rows))


def mastered(drill: str, mp: str) -> bool:
    """Every lineup `drill` began on `mp` is mastered. None begun, or no spot file yet: it is not."""
    kinds = nadefresh.KINDS.get(drill)
    try:
        ss = [s for s in skipped.read("NadeDrill", mp, nadedrill.spot_file(mp)) if not kinds or s.get("nade") in kinds]
    except (OSError, ValueError):
        return False
    done, begun = tally(ss, nadeplan.past_rows(mp))
    return 0 < begun == done


def now(drill: str, focus: str, maps: list[str]) -> str | None:
    """The map `drill` stays on: the first of `maps` not mastered, from `focus` on, round again; None: all are."""
    i = maps.index(focus) if focus in maps else 0
    return next((m for m in maps[i:] + maps[:i] if not mastered(drill, m)), None)


def of(d: dict) -> str | None:
    """now() for a drill of the plan; None without a "focus" in its launch."""
    L = d.get("launch") or {}
    if not L.get("focus") or not (sd := serverdrills.get(d["id"])):
        return None
    return now(d["id"], L["focus"], sd.maps(L.get("maps") or []))


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's (every row): the line once, not again after the hot reload."""
    said = [r.get("line") for r in reps if r.get("event") == "mastered"]
    return [("how many lineups are mastered went to his console once, one row of it", said == [STAGED])]
