"""Which moments a session's review frames take, by its drill: coach.reviewframes.frames' deaths,
evs, spread and gap. A grenade drill its throws' release and burst (coach.throwreview.GRENADE: the
lineups drill's coach.nadeframes, the util drill's never a knife click, review 1797610889), the trade drill
its cue and first shot, never a death cam (coach.tradeframes, review 1797606066), a duel drill its
reps' first shots (coach.repframes), any other the
first shots and deaths with spread frames (a DM also his long sprays, coach.dmsprayframes). Every
drill's rows with a "weapon" give the gun of a frame's shot inside a rep (reps: review 1797609737,
GSI's gun lagged the one his row had); mismatch() counts the frames where GSI's differed."""
from __future__ import annotations

from pathlib import Path

from coach import dmaway, dmsprayframes, repframes, sprayframes, sprayholds, throwreview, tradeframes
from coach import strafelate, strafetaps, strafetoward
from coach.reviewframes import GAP_S, events, weapons

note = sprayframes.note  # Recoil Master: no first shots, frames at his sprays (coach.sprayframes)


def brief(rec: dict) -> dict:
    """The brief's drill parts: a grenade drill's throws, Recoil Master's rifle sprays (coach.sprayholds)."""
    return strafelate.brief(rec) | throwreview.brief(rec.get("drill"), rec.get("rows") or []) | sprayholds.brief(rec) | strafetoward.brief(rec) | strafetaps.brief(rec)


def plan(rec: dict, firsts: list[tuple[float, str]], logs: list[Path] | None = None) -> dict:
    """reviewframes.frames' keyword arguments for the session record's frames."""
    away = dmaway.of(rec)  # DM: no still while out of CS2
    sprays = dmsprayframes.events(rec, logs or []) if rec.get("drill") == "dm" else []
    out = _plan(rec, firsts)
    if sprays:  # beside the shots and deaths every DM has
        out["evs"] = events(firsts, out["deaths"] or []) + sprays
    return out | ({"away": away} if away else {})


def _plan(rec: dict, firsts: list[tuple[float, str]]) -> dict:
    ev, rows = rec.get("evidence") or {}, rec.get("rows") or []
    guns, deaths, reps = ev.get("guns_t"), ev.get("deaths_t"), weapons(rows)
    if sprayframes.on(rec):
        return sprayframes.plan(rec)
    if rec.get("drill") in throwreview.GRENADE:
        return {"deaths": deaths, "evs": throwreview.GRENADE[rec["drill"]][2](rows), "spread": True, "gap": GAP_S, "reps": reps}
    if rec.get("drill") == "trade" and tradeframes.reps(rows):
        return {"deaths": tradeframes.deaths(rows, deaths), "evs": tradeframes.events(rows, firsts, guns),
                "spread": False, "gap": tradeframes.GAP_S, "reps": reps}
    evs = repframes.events(rows, firsts, guns)
    return {"deaths": deaths, "evs": evs, "spread": evs is None, "gap": GAP_S, "reps": reps}


def mismatch(frames: list[dict]) -> int:
    """The frames whose shot's gun, from its rep row, is not the one GSI had (coach.reviewframes)."""
    return sum(isinstance(f.get("shot"), dict) and "gun_gsi" in f["shot"] for f in frames)
