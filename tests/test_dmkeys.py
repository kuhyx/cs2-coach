"""Deathmatch: moving first shots split by key, W/S (running in) and A/D (mid-strafe), each a % of
all first shots, in coach.inputs, judge's rules and the review line (review 1797522606)."""
from __future__ import annotations

import gzip
import json
import tempfile
from pathlib import Path

from coach import dmcounter as dc
from coach import dmdrill as dm
from coach import inputs as IN
from tests.test_ctl_inputs import log
from tests.test_dmnokill import DM, ONE_KILL  # a map of no kill judges nothing (coach.dmnokill)

# W held, A held, W+A held (A/D: it needs the strafe's counter-tap too), S let go 40 ms before,
# A let go last 50 ms before (W a little earlier), D let go 150 ms before (a release stop), still
LINES = ["1000,k+,w,,", "1100,b+,1,,", "1200,k-,w,,",
         "2000,k+,a,,", "2100,b+,1,,", "2200,k-,a,,",
         "3000,k+,w,,", "3010,k+,a,,", "3100,b+,1,,", "3200,k-,a,,", "3210,k-,w,,",
         "4000,k+,s,,", "4200,k-,s,,", "4240,b+,1,,",
         "5000,k+,w,,", "5010,k+,a,,", "5150,k-,w,,", "5200,k-,a,,", "5250,b+,1,,",
         "6000,k+,d,,", "6200,k-,d,,", "6350,b+,1,,",
         "8000,b+,1,,"]


def test_moving_by_key() -> None:
    r = IN.analyze_log(log(LINES), slide_ms=IN.FAST_RELEASE_MS, skip=[])
    assert r["counts"] == {"still": 1, "moving": 5, "counter": 0, "release": 1}
    assert r["moving_keys"] == {"ws": 2, "ad": 3}
    assert (r["moving_ws_pct"], r["moving_ad_pct"]) == (28.6, 42.9)
    slow = IN.analyze_log(log(LINES), skip=[])  # no fast releases: only the held keys move him
    assert slow["moving_keys"] == {"ws": 1, "ad": 2}
    none = IN.analyze_log(log([]), skip=[])
    assert (none["moving_ws_pct"], none["moving_ad_pct"]) == (None, None)


def test_window_adds_every_log() -> None:
    moved: dict[float, str] = {}
    w = IN.analyze_log_window([log(LINES), log(LINES[:2])], [(1000, 1010)], slide_ms=IN.FAST_RELEASE_MS, moved_at=moved)
    assert (w["first_shots"], w["moving_ws_pct"], w["moving_ad_pct"]) == (8, 37.5, 37.5)
    # each moving first shot's key by its time, for the strip's fault (coach.dmfault)
    assert moved == {1001.1: "ws", 1002.1: "ad", 1003.1: "ad", 1004.24: "ws", 1005.25: "ad"}


def test_judge_and_report() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "in.csv.gz"
        with gzip.open(p, "wt") as f:
            f.write("# anchor unix=100.000 xtime=0\n" + "".join(ln + "\n" for ln in LINES))
        (Path(tmp) / "dm.json").write_text(json.dumps({"rule": "tap", "guns": ["weapon_ak47"]}))
        out = dm.judge(DM | {"started": 99.0, "ended": 200.0}, ONE_KILL, [p], [], [(100.0, 110.0)], 600.0, Path(tmp), Path(tmp))
    r = out["rules"]
    assert (r["moving_pct"], r["moving_ws_pct"], r["moving_ad_pct"]) == (71.4, 28.6, 42.9)
    assert "; moving first shots W/S 28.6 %, A/D 42.9 %; median stop to shot" in dm.report(r)


def test_line_needs_both() -> None:
    assert dc.line({"moving_ws_pct": 0.0, "moving_ad_pct": 12.5}) == "; moving first shots W/S 0.0 %, A/D 12.5 %"
    assert dc.line({"moving_ws_pct": 5.0}) == ""  # an older session: no split
