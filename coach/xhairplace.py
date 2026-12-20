"""The xhair drill's placement rep (idea 1797606364-2; review 1797606364: spot 15 failed height 14
times in 17 reps, always 78-136 u LOW, and spot 6 went 14 of 14 LOW; the bias readout and the
head-height line did not move either).

A spot whose last PLACE_LAST judged heights all lie on one side of his head and average more than
PLACE_TIMES x the band on that side is stuck: its next reps are place reps (plugins/XhairReplay/Place.cs,
XhairReplay.Place.cs). He stands frozen, the bot stands frozen and can't shoot, and the rep's clock
starts after he has held his crosshair in the band for 0.5 s (row "place": true, "place_s": the
seconds until he first held it there). The mode ends after PLACE_KEEP kept place reps in a row, and
the heights start over (a place rep's own height is not counted). A test lap's rep takes no part.

Since idea 1797771641-3 (review 1797771641: spot 22 went 0 for 5, always 3-11 degrees LEFT, its height
miss under 2 x its band) a spot is stuck as well when its last SIDE_LAST measured side errors
("side_off", any rep that logged one) all lie over SIDE_DEG the same way, or its last SIDE_LAST
degrees off at first sight ("off_deg", not on a start_visible rep, as the gate) average over OFF_DEG
(2 x GATE_DEG); state "side" and "deg" keep them (plugins/XhairReplay/PlaceSide.cs).

session() gives each spot "place": its state from his earlier reps (state()); the self-test stages a
stuck first spot (stage_rows).
"""
from __future__ import annotations

from coach import xhairhint
from coach.xhairvoid import counted
from coach.xhairscore import GATE_DEG, HEIGHT_TOL, _num, height_kept

PLACE_LAST = 5      # judged heights looked at
PLACE_TIMES = 2.0   # mean |height| over this x the band: stuck
PLACE_KEEP = 2      # kept place reps in a row end the mode
STAGED_H = -60.0    # the self-test's staged misses: 60 u low against a 15 u band
SIDE_LAST = 4       # side errors and degrees off looked at
SIDE_DEG = 3.0      # all over this one way: stuck
OFF_DEG = 2 * GATE_DEG  # mean degrees off over this: stuck


def new() -> dict:
    return {"on": False, "kept": 0, "h": [], "band": [], "side": [], "deg": []}


def band_side(r: dict) -> float:
    """The band on the side this rep missed by (the row's tol_lo / tol_hi, else the flat one)."""
    lo, hi = r.get("tol_lo"), r.get("tol_hi")
    return (-lo if r["height_off"] < 0 else hi) if _num(lo) and _num(hi) else HEIGHT_TOL


def stuck(h: list[float], band: list[float]) -> bool:
    return (len(h) >= PLACE_LAST and (all(x < 0 for x in h) or all(x > 0 for x in h))
            and sum(map(abs, h)) / len(h) > PLACE_TIMES * sum(band) / len(band))


def leans(side: list[float]) -> bool:
    return len(side) >= SIDE_LAST and (all(x > SIDE_DEG for x in side) or all(x < -SIDE_DEG for x in side))


def wide(deg: list[float]) -> bool:
    return len(deg) >= SIDE_LAST and round(sum(deg) / len(deg), 2) > OFF_DEG


def step(st: dict, r: dict) -> bool:
    """The state after rep `r` (a spot's row, not a test lap's); True: the rep was a place rep."""
    placed = r.get("place") is True
    if placed:
        st["kept"] = st["kept"] + 1 if _num(r.get("height_off")) and height_kept(r) else 0
        if st["kept"] >= PLACE_KEEP:
            st.update(new())
        return placed
    st.setdefault("side", [])  # a state saved before idea 1797771641-3
    st.setdefault("deg", [])
    if _num(r.get("side_off")):
        st["side"] = [*st["side"], r["side_off"]][-SIDE_LAST:]
    if _num(r.get("off_deg")) and not r.get("start_visible"):
        st["deg"] = [*st["deg"], r["off_deg"]][-SIDE_LAST:]
    if _num(r.get("height_off")):
        st["h"] = [*st["h"], r["height_off"]][-PLACE_LAST:]
        st["band"] = [*st["band"], band_side(r)][-PLACE_LAST:]
    if not st["on"] and (stuck(st["h"], st["band"]) or leans(st["side"]) or wide(st["deg"])):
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
    sts = {k: {f: list(x) if isinstance(x, list) else x for f, x in v.items()} for k, v in start.items()}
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
    name = ("a spot whose last 5 heights all missed one way by over 2 x the band, or last 4 side errors all over "
            "3 degrees one way, or last 4 degrees off average over 6, gets place reps (clock after "
            "0.5 s in the band, row \"place\" and \"place_s\", never in a test lap, the rule replayed)")
    return [(name, place_ok(reps, STAGED))]
