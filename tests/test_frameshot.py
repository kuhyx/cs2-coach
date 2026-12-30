"""Each review frame labelled with its nearest first shot (review 1797584299): reviewframes.shot,
the stop to shot ms from coach.inputs, and GSI's kill times and guns from coach.session_math."""
from __future__ import annotations

import gzip
from pathlib import Path

from coach import inputs as IN
from coach import reviewframes as R
from coach.session_math import gun_times, kill_times

FIRSTS = [(100.0, "moving"), (103.0, "counter"), (104.0, "still"), (110.0, "release")]
STOPS = {103.0: 80, 110.0: 150}
GUNS = [[90.0, "weapon_usp_silencer"], [102.5, "weapon_ak47"]]


def test_shot_nearest_within_1_5_s() -> None:
    def at(u: float, kills: list | None = [105.0], deaths: list | None = [111.9]) -> dict | str:
        return R.shot(u, 50.0, FIRSTS, STOPS, kills, deaths, GUNS)
    assert at(100.0) == {"t": 50.0, "class": "moving", "stop_to_shot_ms": None, "gun": "weapon_usp_silencer",
                         "kill": False, "death": False}
    assert at(103.4) == {"t": 53.0, "class": "counter", "stop_to_shot_ms": 80, "gun": "weapon_ak47",
                         "kill": True, "death": False}  # the kill 2 s after it
    assert at(110.3)["class"] == "release" and at(110.3)["death"] is True and at(110.3)["kill"] is False
    assert at(104.0, None, None)["kill"] is None and at(104.0, None, None)["death"] is None  # not saved
    assert at(106.0) == "no shot" and at(98.4) == "no shot"
    assert R.shot(80.0, 50.0, [(79.0, "still")], {}, [], [], None)["gun"] is None
    early = [(100.0, "after a tap")]  # a DM's early click (coach.dmfault), on its own shot only
    assert R.shot(100.0, 50.0, FIRSTS, STOPS, [], [], None, early=early)["early"] == "after a tap"
    assert "early" not in R.shot(104.0, 50.0, FIRSTS, STOPS, [], [], None, early=early)


def log(path: Path, lines: list[str]) -> Path:
    with gzip.open(path, "wt") as f:
        f.write("# anchor unix=1000.000 xtime=0\n" + "".join(ln + "\n" for ln in lines))
    return path


def test_stop_to_shot_ms_by_shot_time(tmp_path: Path) -> None:
    p = log(tmp_path / "a.csv.gz", ["1000,k+,a,,", "1500,k-,a,,", "1510,k+,d,,", "1560,k-,d,,", "1600,b+,1,,",
                                    "3000,k+,a,,", "3500,k-,a,,", "3650,b+,1,,", "5000,b+,1,,", "6000,k+,w,,",
                                    "6100,b+,1,,"])
    shots: list = []
    stops: dict = {}
    r = IN.analyze_log_window([p], [(1000, 1010)], shots, stop_at=stops)
    assert [c for _, c in shots] == ["counter", "release", "still", "moving"]
    assert stops == {1001.6: 40, 1003.65: 150} and r is not None
    assert IN.analyze_log(p, skip=[])["median_stop_to_shot_ms"] == 95.0  # the session numbers unchanged


def test_kill_times_and_guns_from_gsi() -> None:
    a = {"drill": "dm", "mode": "deathmatch"}

    def s(t: float, kills: object, gun: str | None = "weapon_ak47", me: bool = True, mode: str = "deathmatch") -> dict:
        return {"t": t, "mode": mode, "me": me, "kills": kills, "gun": gun}
    samples = [s(1, 0, "weapon_knife"), s(2, 0), s(3, 1), s(4, 5, me=False), s(5, None), s(6, 2, "weapon_deagle"),
               s(7, 9, mode="menu"), s(8, 0), s(9, 1, None)]
    assert kill_times(a, samples) == [3, 6, 9]  # a new game's counter starts over
    assert gun_times(a, samples) == [[1, "weapon_knife"], [2, "weapon_ak47"], [6, "weapon_deagle"], [8, "weapon_ak47"]]
