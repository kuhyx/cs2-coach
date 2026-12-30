"""A blind throw on the spot starts with the view turned 30 to 60 degrees to a side (review
1798454969; the plugin's StartOff.cs): facing the target was the side aim itself on 256 of the
book's 597 lineups, so a blind pass checked only the height. The row's "start_off" (degrees,
+ left; null: not turned).

evidence() is the review's comparison, never on his screen: the blind throws turned and not
(older sessions, a call), how many landed and their mean sideways error.
"""
from __future__ import annotations

MIN, MAX = 30.0, 60.0   # StartOff.Min, StartOff.Max
ROUND = 0.2             # degrees: the rows' angles are rounded
MARKS = ("hints", "fade")   # on the spot facing the target: not turned


def _off(a: float, b: float) -> float:
    return (a - b + 180.0) % 360.0 - 180.0


def _sum(rs: list[dict]) -> dict:
    yaw = [abs(r["dyaw"]) for r in rs if isinstance(r.get("dyaw"), (int, float))]
    return {"throws": len(rs), "landed": sum(bool(r.get("landed")) for r in rs),
            "mean_abs_dyaw": round(sum(yaw) / len(yaw), 1) if yaw else None}


def evidence(rows: list[dict]) -> dict:
    """{"blind_start": {"turned", "straight"}}; nothing for a session with no turned throw."""
    rs = [r for r in rows if r.get("view") == "blind" and "result" in r
          and r.get("how") != "stuck" and r.get("shown") is not True]
    turned = [r for r in rs if r.get("start_off") is not None]
    if not turned:
        return {}
    return {"blind_start": {"turned": _sum(turned), "straight": _sum([r for r in rs if r not in turned])}}


def _ask(r: dict) -> list | None:
    return (r.get("placed") or {}).get("ask")


def _turned(r: dict) -> bool:
    """A blind throw's row: MIN to MAX off, placed level, and his client told that yaw."""
    off, p = r.get("start_off"), r.get("placed") or {}
    ask = p.get("ask")
    return (off is not None and MIN <= abs(off) <= MAX and ask is not None and abs(ask[0]) <= ROUND
            and all(p.get(k) and abs(_off(p[k][1], ask[1])) <= ROUND for k in ("queued", "view")))


def _against(r: dict, reps: list[dict]) -> tuple[bool, bool]:
    """(the turn is from where the marks' throws of the lineup stood, clear of its exact angles):
    each (matched, held)."""
    same = [x for x in reps if x.get("label") == r.get("label") and _ask(x)]
    ask = _ask(r)
    facing = [_ask(x)[1] for x in same if x.get("view") in MARKS]
    exact = [_ask(x)[1] for x in same if x.get("view") == "learn"]
    return (all(abs(_off(_off(ask[1], y), r["start_off"])) <= ROUND for y in facing),
            all(abs(_off(ask[1], y)) >= MIN - ROUND for y in exact))


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's rows: every blind throw turned and held, to both sides, nothing else turned."""
    throws = [r for r in reps if "landed" in r]
    blind = [r for r in throws if r.get("view") == "blind" and r.get("shown") is not True]
    ok = [r for r in blind if _turned(r)]
    against = [_against(r, throws) for r in ok]
    marks = {r.get("label") for r in throws if r.get("view") in MARKS and _ask(r)}
    return [("every blind throw started turned 30 to 60 degrees to a side, level, his client told so",
             bool(blind) and len(ok) == len(blind)),
            ("blind throws started to both sides, and no other view was turned",
             {r["start_off"] > 0 for r in ok} == {True, False}
             and all(r.get("start_off") is None for r in throws if r not in blind)),
            ("the turn is from the marks' throws' view and at least 30 degrees off the exact angles",
             any(r.get("label") in marks for r in ok) and all(a and b for a, b in against))]
