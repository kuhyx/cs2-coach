"""coach.countertap (idea 1798650748-4): a fast or a late counter-strafe is one, in the key log (coach.inputs) and
in the Deathmatch strip and score (coach.dmlast). Times are ms before the shot."""
from __future__ import annotations

import gzip

import pytest

from coach import countertap, dmlast, inputs

# session 1798650748: his keys before the first shot of these reps, and the tap's release to the shot
REPS = {7: ("-d1181 +a1181 +d613 -a597 -d333 +a309 -a237", 237),
        11: ("-a1329 +d1329 -d769 +a769 -a329 +d281 -d193", 193),
        14: ("-d1253 +a1253 -a685 +d677 -d309 +a269 -a173", 173)}
RUN = "+d900 "  # a run on D at full speed before the stop


def judged(tmp_path, keys: str) -> tuple[dict, dict, dmlast.Live]:
    """The log's stats, its stop ms by shot, and the strip's Live, over one shot at 5000 ms."""
    ev = [(5000 - int(k[2:]), f"k{k[0]}", k[1]) for k in keys.split()] + [(5000, "b+", "1")]
    path, stop_at = tmp_path / "x.csv.gz", {}
    with gzip.open(path, "wt") as f:
        f.write("# anchor unix=1000.0 xtime=0\n" + "".join(f"{t},{k},{c},,\n" for t, k, c in ev))
    log = inputs.analyze_log(path, [(0, 1e9)], skip=[], stop_at=stop_at)
    live = dmlast.Live()
    for e in ev:
        live.feed(*e)
    return log, stop_at, live


def name(log: dict) -> str:
    return next(k for k, n in log["counts"].items() if n)


@pytest.mark.parametrize("rep", REPS)
def test_a_late_click_after_a_tap_is_a_counter_strafe(tmp_path, rep) -> None:
    """The run key came up 309 to 333 ms before the shot, the tap 24 to 48 ms after it: all three read "release"."""
    keys, ms = REPS[rep]
    log, stop_at, live = judged(tmp_path, keys)
    assert name(log) == "counter" and log["late_pct"] == 100.0  # right, and still marked late
    assert stop_at == {1005.0: ms}
    assert live.shots == [(5000, "counter")] and live.stop == {5000: ms}


def test_a_click_with_the_counter_key_still_down(tmp_path) -> None:
    log, stop_at, live = judged(tmp_path, RUN + "-d100 +a80")
    assert name(log) == "counter" and log["late_pct"] == 0.0
    assert stop_at == {1005.0: 80}  # from the tap: the key has not come up
    assert live.shots == [(5000, "counter")] and live.stop == {5000: 80} and live.speed[5000] <= 73


def test_the_same_click_too_soon_is_still_moving(tmp_path) -> None:
    log, stop_at, live = judged(tmp_path, RUN + "-d20 +a10")
    assert name(log) == "moving" and log["moving_ad_pct"] == 100.0 and stop_at == {}
    assert live.shots == [(5000, "moving")] and live.speed[5000] > 73  # the speed decides first
    assert live.keyed == {5000: "counter"} and live.stop == {5000: 10}  # an early click after a tap (coach.dmfault)


def test_a_counter_key_held_on_is_a_run_the_other_way(tmp_path) -> None:
    log, _, live = judged(tmp_path, RUN + "-d400 +a390 -a100")
    assert name(log) == "release" and live.keyed == {5000: "release"}
    log, _, live = judged(tmp_path, RUN + "-d400 +a390")
    assert name(log) == "moving" and live.shots == [(5000, "moving")] and live.keyed == {5000: "moving"}


def test_no_tap() -> None:
    tap = countertap.tap
    assert tap(1000, {"a": 950}, {"a": 950, "d": 0}, {"d": 940}) == "a"
    assert tap(1000, {"a": 950, "w": 0}, {"a": 950, "w": 0, "d": 0}, {"d": 940}) is None  # W held too: he runs
    assert tap(1000, {"a": 950}, {"a": 950}, {}) is None  # nothing let go yet: his first step
    assert tap(1000, {"a": 950}, {"a": 950, "w": 0}, {"w": 940}) is None  # A after W: no opposite
    assert tap(1000, {}, {}, {"a": 990}) is None  # the log began with A down
    assert tap(1000, {"a": 950}, {"a": 950, "d": 0}, {"d": 829}) is None  # 121 ms apart: a new step
    assert tap(1000, {"a": 849}, {"a": 849, "d": 0}, {"d": 840}) is None  # down 151 ms: it runs him by now
