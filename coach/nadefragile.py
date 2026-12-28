"""The lineups drill's bounce-fragile lineups (NadeDrill Fragile.cs; review 1797862708: B Window HE
missed 262 to 378 u off with 1.2 to 4.2° of aim error while 7.5° of error had landed, and the HUD
said "aim 1° HIGHER" or "aim 2° LOWER", fixes inside his own landed range).

At the release the plugin holds his aim ([dpitch, dyaw]) against the lineup's landed range this
session: the box of its centred landings (CENTRED_MIN or more), else of all its landings as many,
each axis widened by SLACK degrees. Inside it the why has no aim part, and a plain miss that nothing
else explains says "BOUNCED 328" in place of "MISSED 328". A plain aimed miss's row says
"aim_in_range" (null: no range yet); after N in range in a session the lineup's rows say "fragile".

lineups() gives the review, per lineup fragile in its latest session, his feet ("stand_off", coach.nadestand)
on its landed throws next to its in-range misses: "tighten_stand" with a "stand_tol" (units) when the
misses' median sat further off than every landing, so the STOOD part names feet past it (the plugin's
StandOff.Say is SAY u; never under TOL_MIN, where StandOff.Text could name no axis); else "swap":
his feet don't tell the misses apart, and coach.nadeplan serves another way to the same landing
(coach.nadeways) in its place (swaps()); "no_feet": not logged on both sides. A later session of
the lineup that is not fragile clears it. A lineup tagged by nadeknife.N knife-edge misses (aim and feet
on the book, coach.nadeknife; those from before its first landing too, coach.nadeknifeback) is "swap" whatever
the rest says. One whose mark moved to a safer aim is "safer_aim" while it is not fragile there: the next plan
keeps it, its mark there ("safe_off", [dpitch, dyaw] off the book). Rows from before that rule (no "knife_before")
are judged by it now: Cart From CT Apts and Banana of session 1798457104 leave the next plan.
"""
from __future__ import annotations

import math
from statistics import median

from coach import nadeknife, nadeknifeback, nadesets, nadeways
from coach.nadestand import off

SLACK, N, CENTRED_MIN = 2.0, 3, 3   # the plugin's Fragile.Slack, Fragile.N, LandBox.CentredMin
SAY, TOL_MIN = 8.0, 6.0             # units: StandOff.Say; the tightest stand_tol
AIM = ("° HIGHER", "° LOWER", "° more ", " OK")   # an aim fix's words in a why (LandBox.cs)


def _aim(r: dict) -> tuple[float, float] | None:
    a = r.get("dpitch"), r.get("dyaw")
    return a if all(isinstance(x, (int, float)) for x in a) else None   # type: ignore[return-value]


def inside(rng: list[tuple[float, float]], aim: tuple[float, float]) -> bool:
    """Fragile.In: `aim` inside the box of `rng`, or within SLACK of its edge, on both axes."""
    return all(min(a[k] for a in rng) - SLACK <= aim[k] <= max(a[k] for a in rng) + SLACK for k in (0, 1))


def expected(rows: list[dict]) -> list[bool | None]:
    """Per row (in order): its "aim_in_range" from the earlier rows of its lineup and session."""
    lands: dict[tuple, list] = {}
    cents: dict[tuple, list] = {}
    out: list[bool | None] = []
    for r in rows:
        key, aim, rush = (r.get("session"), r.get("label")), _aim(r), r.get("rush") is True
        c, ls = cents.get(key, []), lands.get(key, [])
        rng = _range(c, ls)
        out.append(inside(rng, aim) if rng and aim and r.get("result") == "missed" and not rush else None)
        _add(r, key, aim, lands, cents)
    return out


def _range(c: list, ls: list) -> list | None:
    """The landed range: the centred landings' aims (CENTRED_MIN or more), else every landing's as many; None: none yet."""
    return c if len(c) >= CENTRED_MIN else ls if len(ls) >= CENTRED_MIN else None


def _add(r: dict, key: tuple, aim: tuple | None, lands: dict, cents: dict) -> None:
    if r.get("result") == "landed" and aim and r.get("rush") is not True:
        lands.setdefault(key, []).append(aim)
        if r.get("grade") == "centred":
            cents.setdefault(key, []).append(aim)


def in_range(rows: list[dict]) -> list[bool]:
    """Per row: its aim inside its lineup's landed range over all of its session's rows (coach.nadeselfflash)."""
    lands: dict[tuple, list] = {}
    cents: dict[tuple, list] = {}
    for r in rows:
        _add(r, (r.get("session"), r.get("label")), _aim(r), lands, cents)
    rngs = {k: _range(cents.get(k, []), ls) for k, ls in lands.items()}
    return [bool((rng := rngs.get((r.get("session"), r.get("label")))) and (a := _aim(r)) and inside(rng, a)) for r in rows]


def _span(xs: list[float]) -> list[float] | None:
    return [round(min(xs), 1), round(max(xs), 1)] if xs else None


def lineups(rows: list[dict]) -> dict[str, dict]:
    """Label -> its verdict, for each lineup its latest session left fragile or on a safer aim (see the module)."""
    latest: dict[str, str] = {}
    for r in rows:
        if "aim_in_range" in r:
            latest[str(r.get("label"))] = str(r.get("session"))
    out = {}
    for label, sid in latest.items():
        g = [r for r in rows if str(r.get("label")) == label and str(r.get("session")) == sid and "aim_in_range" in r]
        now = nadeknifeback.replay(g)[-1]
        fragile = g[-1].get("fragile") is True if "knife_before" in g[-1] else now.fragile
        safe = None if fragile else g[-1].get("safe_off")
        if not fragile and not safe:
            continue
        land = [x for r in g if r.get("landed") is True and (x := off(r)) is not None]
        miss = [x for r in g if r.get("aim_in_range") is True and (x := off(r)) is not None]
        tol = max(TOL_MIN, float(math.ceil(max(land)))) if land else None
        knife = now.edge   # knife-edge misses on its mark (coach.nadeknifeback): his feet were on the spot
        verdict = "safer_aim" if safe else "swap" if knife >= nadeknife.N else "no_feet" if not land or not miss \
            else "tighten_stand" if tol < SAY and median(miss) > tol else "swap"
        out[label] = {"session": sid, "misses_in_range": sum(r.get("aim_in_range") is True for r in g),
                      "landed_feet_u": _span(land), "missed_feet_u": _span(miss), "verdict": verdict,
                      "knife_edge": knife, "stand_tol": tol if verdict == "tighten_stand" else None, "safe_off": safe}
    return out


def swaps(rows: list[dict], book: list[dict]) -> set[str]:
    """The "swap" lineups that have another way to their landing in `book` (coach.nadeways): served in their place."""
    swap = {k for k, v in lineups(rows).items() if v["verdict"] == "swap"}
    return {s["label"] for g in nadesets.sets(book, nadeways._same) if len(g) > 1 for s in g if s["label"] in swap}


def tols(rows: list[dict]) -> dict[str, dict]:
    """Label -> {"stand_tol": units} for the "tighten_stand" lineups, {"safe_off": [dpitch, dyaw]} for the
    "safer_aim" ones (the plan puts it on the spot)."""
    return {k: {f: v[f]} for k, v in lineups(rows).items() for f in ("stand_tol", "safe_off") if v[f]}


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """`rows`: the self-test's throw rows, in order."""
    want = expected(rows)
    inr = [r for r, w in zip(rows, want) if w]
    tagged = all(r.get("fragile") is w.fragile for r, w in zip(rows, nadeknifeback.replay(rows)))
    return [("every row replayed the bounce rule on B Window's numbers right (fragile_rule_ok)",
             bool(rows) and all(r.get("fragile_rule_ok") is True for r in rows)),
            (f"every plain aimed miss said whether its aim sat in its lineup's landed range (aim_in_range; {len(inr)} in range), "
             "those in range named no aim fix", bool(rows) and all(r.get("aim_in_range") is w for r, w in zip(rows, want))
             and not any(a in str(r.get("why")) for r in inr for a in AIM)),
            (f"a lineup was tagged fragile from its {N}th in-range miss of the session on (or its {nadeknife.N}nd knife-edge miss, those before its first landing too)", tagged),
            *nadeknife.checks(rows), *nadeknifeback.checks(rows)]
