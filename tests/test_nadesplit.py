"""coach.nadesplit: a fragile lineup's mark moves off the edge where landings and misses split (idea 1798456040-2),
on the Jungle&Connector rows the plugin replays on every throw (KnifeSplit.cs)."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from coach import nadecomeback, nadefragile, nadeknife, nadesplit
from coach import nadeknifeback as K
from test_nadeknifeback import UP, lines, logged

CS = (Path(__file__).parents[1] / "plugins/NadeDrill/KnifeSplit.cs").read_text()


def jungle(**k: object) -> list[dict]:
    import json
    raw = re.search(r'const string Jungle = """(.*?)"""', CS, re.S)
    assert raw
    return [{"session": "s1", "label": "J", "t": float(i), "stand_off": [0, 0], "aim_in_range": None,
             "landed": '"landed"' in ln} | json.loads(ln) | k for i, ln in enumerate(raw[1].strip().splitlines())]


def test_constants_match_the_plugin() -> None:
    for name, v in (("SplitLands", nadesplit.LANDS), ("SplitMisses", nadesplit.MISSES), ("SplitBeside", nadesplit.BESIDE)):
        assert float(re.search(rf"{name} = ([\d.]+);", CS)[1]) == v


def test_jungle_moves_up_at_the_second_bounce() -> None:
    w = K.replay(jungle(**UP))
    assert not any(s.move for s in w[:-1]) and w[-1].safe and w[-1].move == [-0.18, 0.0]
    assert not w[-1].fragile and w[-1].edge == 0   # a fresh log there: nothing to drop or swap
    assert not any(s.move for s in K.replay(jungle()))   # no "body" logged
    rows = logged(jungle(**UP))
    assert rows[-1]["safe_off"] == [-0.18, 0.0]
    assert nadefragile.lineups(rows)["J"]["verdict"] == "safer_aim"


def _log(up: list, off: list, edge: int = 2) -> K.Log:
    log = K.Log()
    log.up, log.off, log.held = up, off, edge
    return log


def test_the_split_rules() -> None:
    up = [(0.1, 0.0), (0.7, 0.0), (0.5, 0.05), (0.2, 0.0)]
    below, above = (-0.2, 0.0), (1.0, 0.0)
    assert nadesplit.split(_log(up, [below, above])) == pytest.approx([0.4, 0.0])   # both sides: the middle
    assert nadesplit.split(_log(up, [below, below])) == [0.7, 0.0]           # one side: the far end
    assert nadesplit.split(_log(up, [above, above])) == [0.1, 0.0]
    assert nadesplit.split(_log([(0.1, 0.0)] * 3 + [(0.7, 0.0)], [below, below])) is None   # a lone far landing
    assert nadesplit.split(_log(up, [below, above], edge=1)) is None         # not fragile
    assert nadesplit.split(_log(up[:3], [below, above])) is None             # too few landings
    assert nadesplit.split(_log(up, [below])) is None                        # one miss
    assert nadesplit.split(_log(up, [below, below, (0.5, 0.0)])) is None     # a miss among the landings
    assert nadesplit.split(_log(up, [below, (-0.2, 0.5)])) is None           # the other is not beside
    assert nadesplit.split(_log([(0.0, 0.0)] * 4, [(0.1, 0.0)] * 2)) is None   # too near the new mark


def test_only_plain_upright_misses_count() -> None:
    up, off = [], []
    r = {"result": "missed", "stand_off": [0, 0], "why": "aim 1° LOWER, 0.2° more LEFT"}
    nadesplit.add(up, off, r, (1, 1))
    nadesplit.add(up, off, r | {"result": "bounced", "why": ""}, (2, 2))
    for k in ({"why": "STAND-STILL lineup: you jumped (up 136 u/s), aim 2° HIGHER"}, {"why": None},
              {"stand_off": [3, 0]}, {"stand_off": None}, {"result": "wrong_lineup"}):
        nadesplit.add(up, off, r | k, (3, 3))
    assert up == [] and off == [(1, 1), (2, 2)]


def test_a_bounce_can_be_knife_edge_and_is_no_bounced_run() -> None:
    proof = {"session": "s", "label": "x", "shown": False, "aim_01": [0, 0]}
    bounce = proof | {"result": "bounced", "knife_edge": True, "stand_off": [0, 0], "why": "", "first": False, "level": "blind"}
    checks = nadeknife.checks([proof | {"result": "landed", "landed": True, "level": "blind"}, bounce])
    assert checks[-1][1]
    run = [{"label": "x", "result": "bounced", "knife_edge": True}] * 3
    assert nadecomeback.bounced_learns(run) == []
