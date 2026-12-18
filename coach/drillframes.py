"""Which moments a session's review frames take, by its drill: coach.reviewframes.frames' deaths,
evs, spread and gap. The lineups drill its release and burst (coach.nadeframes), the trade drill
its cue and first shot, never a death cam (coach.tradeframes, review 1797606066), a duel drill its
reps' first shots (coach.repframes), any other the first shots and deaths with spread frames."""
from __future__ import annotations

from coach import nadeframes, repframes, tradeframes
from coach.reviewframes import GAP_S


def plan(rec: dict, firsts: list[tuple[float, str]]) -> dict:
    """reviewframes.frames' keyword arguments for the session record's frames."""
    ev, rows = rec.get("evidence") or {}, rec.get("rows") or []
    guns, deaths = ev.get("guns_t"), ev.get("deaths_t")
    if rec.get("drill") == "nades":
        return {"deaths": deaths, "evs": nadeframes.events(rows), "spread": True, "gap": GAP_S}
    if rec.get("drill") == "trade" and tradeframes.reps(rows):
        return {"deaths": tradeframes.deaths(rows, deaths), "evs": tradeframes.events(rows, firsts, guns),
                "spread": False, "gap": tradeframes.GAP_S}
    evs = repframes.events(rows, firsts, guns)
    return {"deaths": deaths, "evs": evs, "spread": evs is None, "gap": GAP_S}
