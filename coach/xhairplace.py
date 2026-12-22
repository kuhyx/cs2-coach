"""The xhair drill's placement rep (idea 1797606364-2; review 1797606364: spot 15 failed height 14
times in 17 reps, always 78-136 u LOW, and spot 6 went 14 of 14 LOW; the bias readout and the
head-height line did not move either).

A spot whose last PLACE_LAST judged heights all lie on one side of his head and average more than
PLACE_TIMES x the band on that side is stuck: its next reps are place reps (plugins/XhairReplay/Place.cs,
XhairReplay.Place.cs). He stands frozen, the bot stands frozen and can't shoot, and the rep's clock
starts after he has held his crosshair in the band for 0.5 s (row "place": true, "place_s": the
seconds until he first held it there). The mode ends after PLACE_KEEP kept place reps in a row, and
the heights start over (a place rep's own height is not counted). A test lap's rep takes no part.

session() gives each spot "place": its state from his earlier reps (state()); the self-test stages a
stuck first spot (stage_rows).
"""
from __future__ import annotations

from coach import xhairhint
from coach.xhairvoid import counted
from coach.xhairscore import HEIGHT_TOL, _num, height_kept

PLACE_LAST = 5      # judged heights looked at
PLACE_TIMES = 2.0   # mean |height| over this x the band: stuck
PLACE_KEEP = 2      # kept place reps in a row end the mode
STAGED_H = -60.0    # the self-test's staged misses: 60 u low against a 15 u band


def new() -> dict:
    return {"on": False, "kept": 0, "h": [], "band": []}


def band_side(r: dict) -> float:
    """The band on the side this rep missed by (the row's tol_lo / tol_hi, else the flat one)."""
    lo, hi = r.get("tol_lo"), r.get("tol_hi")
    return (-lo if r["height_off"] < 0 else hi) if _num(lo) and _num(hi) else HEIGHT_TOL


def stuck(h: list[float], band: list[float]) -> bool:
    return (len(h) >= PLACE_LAST and (all(x < 0 for x in h) or all(x > 0 for x in h))
            and sum(map(abs, h)) / len(h) > PLACE_TIMES * sum(band) / len(band))


def step(st: dict, r: dict) -> bool:
    """The state after rep `r` (a spot's row, not a test lap's); True: the rep was a place rep."""
    placed = r.get("place") is True
    if placed:
        st["kept"] = st["kept"] + 1 if _num(r.get("height_off")) and height_kept(r) else 0
        if st["kept"] >= PLACE_KEEP:
            st.update(new())
    elif _num(r.get("height_off")):
        st["h"] = [*st["h"], r["height_off"]][-PLACE_LAST:]
        st["band"] = [*st["band"], band_side(r)][-PLACE_LAST:]
        if not st["on"] and stuck(st["h"], st["band"]):
            st.update(on=True, kept=0)
    return placed


def state(rows: list[dict]) -> dict:
    """A spot's place state after its earlier rows (oldest first)."""
    st = new()
    for r in rows:
        if not _num(r.get("test")):
            step(st, r)
    return st


def replay(reps: list[dict], start: dict[int, dict]) -> list[bool]:
    """Each rep row's expected "place" by the rule, from the spots' states before (`start`, by spot)."""
    sts = {k: {**v, "h": list(v["h"]), "band": list(v["band"])} for k, v in start.items()}
    out = []
    for r in reps:
        st = sts.setdefault(r.get("spot"), new())
        out.append(st["on"] and not _num(r.get("test")))
        if not _num(r.get("test")):
            step(st, r | {"place": out[-1]})
    return out


def stage_rows(first: dict | None) -> list[dict]:
    """The self-test's history rows for its first spot: the hint's (xhairhint) and PLACE_LAST
    judged misses, 60 u LOW against a 15 u band (weigh() matches label and match_deg)."""
    if not first:
        return []
    miss = {"label": first["label"], "match_deg": first["match_deg"], "result": "height", "height_off": STAGED_H,
            "tol_lo": -15.0, "tol_hi": 15.0}
    return xhairhint.stage_rows(first) + [dict(miss) for _ in range(PLACE_LAST)]


def place_ok(reps: list[dict], start: dict[int, dict]) -> bool:
    """The self-test's check: every rep logs "place" and "place_s" (a number exactly on a place
    rep), one rep was a place rep, and the flags are the rule's replayed from the staged history."""
    rs = [r for r in reps if counted(r)]  # a void rep used no place rep
    return (any(r.get("place") is True for r in rs) and all("place_s" in r and _num(r["place_s"]) == (r.get("place") is True) for r in rs)
            and [r.get("place") for r in rs] == replay(rs, start))


STAGED = {1: state(stage_rows({"label": "", "match_deg": 0}))}  # the self-test's starting states: the first spot stuck


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    name = ("a spot whose last 5 heights all missed one way by over 2 x the band gets place reps (clock after "
            "0.5 s in the band, row \"place\" and \"place_s\", never in a test lap, the rule replayed)")
    return [(name, place_ok(reps, STAGED))]
