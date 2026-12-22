"""Deathmatch: a first shot within FAST_RELEASE_MS of letting go of the key is a moving one, and
stop to shot is told for counter and release stops apart (review 1797522104)."""
from __future__ import annotations

import gzip
import json
import tempfile
from pathlib import Path

from coach import dmdrill as dm
from coach import inputs as IN
from tests.test_ctl_inputs import log
from tests.test_dmnokill import DM, ONE_KILL  # a map of no kill judges nothing (coach.dmnokill)

# three release stops (40, 79 and 150 ms to the shot) and a counter-strafe (40 ms after d up)
LINES = ["1000,k+,a,,", "1200,k-,a,,", "1240,b+,1,,",
         "2000,k+,a,,", "2200,k-,a,,", "2279,b+,1,,",
         "3000,k+,a,,", "3200,k-,a,,", "3350,b+,1,,",
         "4000,k+,a,,", "4300,k-,a,,", "4310,k+,d,,", "4360,k-,d,,", "4400,b+,1,,"]


def test_a_fast_release_is_moving() -> None:
    r = IN.analyze_log(log(LINES), slide_ms=IN.FAST_RELEASE_MS, skip=[])
    assert r["counts"] == {"still": 0, "moving": 2, "counter": 1, "release": 1}  # 40 and 79 ms: still sliding
    assert IN.analyze_log(log(LINES), skip=[])["counts"]["release"] == 3  # without it: every release a stop
    assert IN.FAST_RELEASE_MS < IN.SLIDE_MS  # DM's is the fast part of the slide only


def test_stop_to_shot_by_how_he_stopped() -> None:
    r = IN.analyze_log(log(LINES), slide_ms=IN.FAST_RELEASE_MS, skip=[])  # a release counted moving still counts
    assert (r["median_stop_to_shot_ms"], r["median_counter_stop_ms"], r["median_release_stop_ms"]) == (59.5, 40, 79)
    w = IN.analyze_log_window([log(LINES), log(LINES[:3])], [(1000, 1010)], slide_ms=IN.FAST_RELEASE_MS)
    assert (w["median_stop_to_shot_ms"], w["median_counter_stop_ms"], w["median_release_stop_ms"]) == (40, 40, 59.5)
    still = IN.analyze_log(log(["1000,b+,1,,"]), skip=[])
    assert (still["median_stop_to_shot_ms"], still["median_counter_stop_ms"], still["median_release_stop_ms"]) == (None,) * 3
    assert IN.medians({"release": [100]}) == {"median_stop_to_shot_ms": 100, "median_counter_stop_ms": None,
                                              "median_release_stop_ms": 100}


def test_judge_counts_a_fast_release_as_moving() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "in.csv.gz"
        with gzip.open(p, "wt") as f:
            f.write("# anchor unix=100.000 xtime=0\n" + "".join(ln + "\n" for ln in LINES))
        (Path(tmp) / "dm.json").write_text(json.dumps({"rule": "tap", "guns": ["weapon_ak47"]}))
        out = dm.judge(DM | {"started": 99.0, "ended": 200.0}, ONE_KILL, [p], [], [(100.0, 110.0)], 600.0, Path(tmp), Path(tmp))
    r = out["rules"]
    assert (r["moving_pct"], r["moving_n"]) == (50.0, 2)
    assert (r["stop_to_shot_ms"], r["counter_stop_ms"], r["release_stop_ms"]) == (59.5, 40, 79)
    assert "; median stop to shot 60 ms (counter 40, release 79)" in dm.report(r)
