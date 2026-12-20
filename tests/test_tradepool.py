"""Trade sessions serve 5+ spots (review 1797770943): coach.tradepool, the launch's maps (coach.tradedrill.maps)."""
from __future__ import annotations

import json
from pathlib import Path

from coach import tradedrill as T
from coach import tradepool as P
from coach import tradereach as R


def spot(label: str, x: float = 0.0) -> dict:
    return {"label": f"Mate down at {label}", "me": {"weapon": "weapon_ak47", "pos": [x, 0.0, 0.0]},
            "killer": {"pos": [1.0, 2.0, 3.0]}, "killer_dist": 500, "outcome": "missed"}


def write(folder: Path, mp: str, n: int) -> None:
    T.spot_file(mp, folder).write_text(json.dumps([spot("Underpass", float(i)) for i in range(n)]))


def test_a_map_short_of_5_gives_way_to_one_with_5_or_more(tmp_path: Path) -> None:
    write(tmp_path, "de_mirage", 2)
    write(tmp_path, "de_dust2", 9)
    write(tmp_path, "de_inferno", 5)
    assert T.maps(["de_mirage", "de_dust2", "de_nuke", "de_inferno"], tmp_path) == ["de_dust2", "de_inferno"]


def test_none_with_5_the_most(tmp_path: Path) -> None:
    write(tmp_path, "de_mirage", 2)
    write(tmp_path, "de_dust2", 3)
    write(tmp_path, "de_nuke", 3)
    assert T.maps(["de_mirage", "de_dust2", "de_nuke"], tmp_path) == ["de_dust2", "de_nuke"]
    assert T.maps(["de_mirage"], tmp_path) == ["de_mirage"]
    assert T.maps(["de_ancient"], tmp_path) == []
    write(tmp_path, "de_ancient", 0)
    assert T.maps(["de_ancient"], tmp_path) == []  # an empty spot file: no session


def test_spots_out_of_reach_do_not_count(tmp_path: Path) -> None:
    write(tmp_path, "de_dust2", 5)
    write(tmp_path, "de_mirage", 4)
    gone = {"event": R.EVENT, "map": "de_dust2", "label": "Mate down at Underpass", "me": [0.0, 0.0, 0.0],
            "killer": [1.0, 2.0, 3.0]}
    files = {m: T.spot_file(m, tmp_path) for m in ("de_dust2", "de_mirage")}
    assert P.maps(files, []) == ["de_dust2"]
    assert P.maps(files, [gone]) == ["de_dust2", "de_mirage"]  # 4 and 4 usable: the most, both
    assert P.maps(files, [gone, gone | {"me": [1.0, 0.0, 0.0]}]) == ["de_mirage"]
    assert P.usable("de_dust2", files["de_dust2"], [gone]) == 4
