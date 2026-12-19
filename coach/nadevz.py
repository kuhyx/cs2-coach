"""The jump speed a jumpthrow lineup's throws land with: his own, not the lineup's (review
1797683317: both Dust2 jumpthrows took 280 u/s up as "the lineup's"; his landed throws were at 126
to 213 u/s, so "up 149 u/s, the lineup's 280" was on every miss and never explained one, and it
kept the why from ever being empty, which coach.nadesuspect's target_suspect check needs).

Once MIN or more of his throws of a lineup landed with their release logged (the plugin's "vz",
up at the release, Release.cs), the session's spot carries "vz_ok": [min, max] of them. The
plugin's Release.Parts then names the speed only when his is more than Release.VzTol outside that
range ("up 260 u/s, your landed 126-211"); until then only inside the timing part, when the jump's
timing is off as well. A why made only of the old speed part (the unmeasured "the lineup's"
reference, rows before this) counts as empty for nadesuspect: nothing measured wrong in it. One
against his own range is a measured reason and stays one.
"""
from __future__ import annotations

import re

MIN = 3          # landed throws before his range is the reference
JUMPED = 50.0    # u/s up: a throw under it did not jump (the plugin's "jump" part)
SPEED = re.compile(r"up -?\d+ u/s, the lineup's -?\d+")   # the old speed part alone
TEST_VZ = 200.0  # the plugin's TestVz (Release.cs): a self-test jumpthrow's speed up at the release
TEST_OK = [120.0, 150.0]   # the self-test's staged range: TEST_VZ is over VzTol (30) above it


def jumps(s: dict) -> bool:
    """The plugin's Spot.Jumps."""
    v = s.get("vel") or []
    return s.get("how") == "jumpthrow" or len(v) == 3 and v[2] > 100.0


def ok(label: str, rows: list[dict]) -> list[float] | None:
    """[min, max] of his landed jumped throws' speed up at the release; None with fewer than MIN."""
    vz = [float(r["vz"]) for r in rows if r.get("label") == label and r.get("landed") is True
          and isinstance(r.get("vz"), (int, float)) and r["vz"] >= JUMPED]
    return [min(vz), max(vz)] if len(vz) >= MIN else None


def mark(pick: list[dict], rows: list[dict]) -> list[dict]:
    """A session's spots, each jumpthrow lineup with his range once known ("vz_ok")."""
    out = []
    for s in pick:
        k = ok(s["label"], rows) if jumps(s) else None
        out.append({**s, "vz_ok": k} if k else s)
    return out


def empty(why: object) -> bool:
    """A why nothing measured is wrong in: "" or only the old speed part (None: an old row, unknown)."""
    return isinstance(why, str) and (why == "" or SPEED.fullmatch(why) is not None)


def checks(throws: list[dict], suffix: str) -> list[tuple[str, bool]]:
    """The self-test's: the jumpthrow copy (label ending `suffix`), staged with TEST_OK and thrown
    at TEST_VZ, logs that speed and its late miss names it against his range."""
    lo, hi = TEST_OK
    climb = [r for r in throws if str(r.get("label")).endswith(suffix)]
    part = f"(up {TEST_VZ:.0f} u/s, your landed {lo:.0f}-{hi:.0f})"
    return [("a jumpthrow lineup's speed up is judged against his own landed range: its late miss names it",
             bool(climb) and all(r.get("vz") == TEST_VZ for r in climb)
             and any(part in str(r.get("why")) for r in climb if not r["landed"]))]
