"""coach.utilgap: the util spots farthest behind his match throw first, one behind it twice a lap."""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

from coach import serverdrills
from coach import utildrill as U
from coach import utilgap as G


def spot(label: str, match: float, need: float = 2.0, side: str = "T") -> dict:
    return {"label": label, "match": match, "need": need, "side": side}


def test_last_is_his_last_throw_there_not_shown() -> None:
    ss = [spot("A", 3.6), spot("A", 3.0), spot("B", 0.8)]
    rows = [{"label": "A", "match": 3.6, "hit": 0.8}, {"label": "A", "match": 3.6, "hit": 4.0, "shown": True},
            {"label": "A", "match": 3.0, "hit": 0.0}, {"label": "A", "match": 3.6, "hit": 1.5}]
    assert [s["last"] for s in G.last(ss, rows)] == [1.5, 0.0, None]


def test_order_never_thrown_first_then_largest_gap() -> None:
    # review 1797520807: Palace Alley 3.6 -> 0.8, Back Alley 0.8 -> 0.3, Palace Interior 0 -> 1.8, Shop 4.8 -> 4.7, A site 3 -> 0
    ss = [spot("PA", 3.6) | {"last": 0.8}, spot("BA", 0.8) | {"last": 0.3}, spot("PI", 0.0) | {"last": 1.8},
          spot("Shop", 4.8) | {"last": 4.7}, spot("A", 3.0) | {"last": 0.0}, spot("new", 1.0) | {"last": None}]
    assert [s["label"] for s in G.order(ss)] == ["new", "A", "PA", "BA", "Shop", "PI"]
    assert [s["label"] for s in ss if G.behind(s["match"], s["need"], s["last"])] == ["PA", "A"]
    assert not G.behind(3.0, 2.0, None)


def test_past_rows_of_the_map(tmp_path: Path) -> None:
    f = tmp_path / "results.jsonl"
    assert G.past_rows("de_mirage", f) == []
    f.write_text("\n".join([json.dumps({"map": "de_mirage", "hit": 1.0}), "not json",
                            json.dumps({"map": "de_dust2", "hit": 1.0}), json.dumps({"map": "de_mirage", "event": "complete"})]))
    assert G.past_rows("de_mirage", f) == [{"map": "de_mirage", "hit": 1.0}]
    live = serverdrills.folder("util")   # the conftest's server home
    live.mkdir(parents=True)
    (live / "results.jsonl").write_text(f.read_text())
    assert G.past_rows("de_mirage") == [{"map": "de_mirage", "hit": 1.0}]


def test_session_orders_by_his_past_rows(tmp_path: Path) -> None:
    U.spot_file("de_mirage", tmp_path).write_text(json.dumps([spot("PA", 3.6), spot("Shop", 4.8), spot("A", 3.0, side="CT")]))
    past = [{"label": "PA", "match": 3.6, "hit": 0.8}, {"label": "Shop", "match": 4.8, "hit": 4.7},
            {"label": "A", "match": 3.0, "hit": 0.0}]
    s = U.session("de_mirage", tmp_path, past=past)
    assert [(x["label"], x["last"]) for x in s["spots"]] == [("A", 0.0), ("PA", 0.8), ("Shop", 4.7)]
    assert [x["label"] for x in U.session("de_mirage", tmp_path)["spots"]] == ["PA", "Shop", "A"]   # no rows yet


def row(spot: int, hit: float, tri: int = 1, lap: int = 1, again: bool = False, match: float = 3.0, **kw) -> dict:
    return {"spot": spot, "hit": hit, "try": tri, "lap": lap, "again": again, "match": match, "need": 2.0} | kw


def test_served_again_exactly_when_behind() -> None:
    good = [row(1, 0.0), row(1, 1.0, 2), row(2, 3.0), row(2, 0.0, 2, shown=True), row(3, 0.0, match=1.0),
            row(1, 2.0, again=True), row(1, 0.0, 2, again=True),
            row(1, 3.0, lap=2), row(1, 0.0, 2, lap=2, shown=True)]
    assert G.served(good)
    assert not G.served([r for r in good if not r["again"]])   # spot 1 behind, never came again
    assert not G.served(good[:2] + [row(2, 0.0), row(2, 3.0, 2), row(2, 3.0, again=True)] + good[5:])   # spot 2 had beaten it
    assert not G.served([row(1, 3.0), row(2, 3.0)])   # nothing came again: the check proves nothing
    assert not G.served([])
