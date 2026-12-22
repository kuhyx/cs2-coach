"""Seen means a head trace or a hit, not Game.Spotted (review 1797711430): coach.tradeseen and the plugin's sources."""
from __future__ import annotations

from coach import tradedrill, tradesight
from coach import tradeseen as S
from coach.paths import ROOT

PLUGIN = ROOT / "plugins" / "TradeDrill"


def row(**kw: object) -> dict:
    return {"result": "lost", "saw_s": 0.8, "saw_by": "trace", "my_hits": 0, "saw_pos": [1.0, -2.5, 3],
            "saw_view_off_deg": 12.5, "saw_traces_of_3": 2, "first_shot_s": 1.9, "shot_pos": [90.0, -2.5, 3]} | kw


def test_fine() -> None:
    assert S.fine(row()) and S.fine(row(saw_by="spotted")) and S.fine(row(saw_by="hit", my_hits=2))
    assert S.fine(row(result="missed_unseen", saw_s=None, saw_by=None))
    assert not S.fine(row(saw_by=None))                   # saw_s without its saw_by
    assert not S.fine(row(saw_s=None))                    # saw_by without its saw_s
    assert not S.fine(row(saw_by="radar"))
    assert not S.fine(row(result="missed_unseen", saw_s=None, saw_by=None, my_hits=5))   # the review's 531
    assert not S.fine(row(result="missed_unseen", my_hits=1))


def test_where() -> None:
    never = {"saw_s": None, "saw_by": None, "saw_pos": None, "saw_view_off_deg": None, "saw_traces_of_3": None}
    assert S.where(row()) and S.where(row(saw_traces_of_3=3)) and S.where(row(first_shot_s=None, shot_pos=None))
    assert S.where(row(**never)) and S.where(row(saw_by="hit", saw_traces_of_3=0))
    assert S.where(row(saw_by="spotted", saw_traces_of_3=None))
    for bad in ({"shot_pos": None}, {"first_shot_s": None}, {"shot_pos": [1, 2]}, {"saw_pos": None}, {"saw_pos": "x"},
                {"saw_view_off_deg": None}, {"saw_view_off_deg": 300}, {"saw_traces_of_3": 1}, {"saw_traces_of_3": 4},
                {"saw_traces_of_3": None}, {"saw_by": "spotted"}, {"saw_by": "hit", "saw_traces_of_3": None}):
        assert not S.where(row(**bad)), bad
    for k in ("saw_pos", "saw_view_off_deg", "saw_traces_of_3"):
        assert not S.where(row(**never | {k: row()[k]})), k   # never saw him: none of them


def test_checks() -> None:
    assert S.checks([row(), row(saw_by="hit", my_hits=1)]) == [(S.CHECK, True), (S.WHERE, True)]
    assert S.checks([row(saw_by="spotted")])[0] == (S.CHECK, False)   # no trace or hit sight at all
    assert S.checks([row(), row(saw_by="x")])[0] == (S.CHECK, False) and S.checks([]) == [(S.CHECK, False), (S.WHERE, False)]
    assert S.checks([row(), row(saw_pos=None)]) == [(S.CHECK, True), (S.WHERE, False)]
    assert S.CHECK in [c for c, _ in tradesight.checks([row()], 5.0)]
    assert "saw_by" in tradedrill.TEST_FIELDS


def test_plugin_sources() -> None:
    seen = (PLUGIN / "TradeDrill.Seen.cs").read_text()
    for s in ("Seen.HeadVisible(me, k)", "trace ?? Game.Spotted(k, me)", '"spotted" : "trace"', 'NoteSaw("hit")',
              '["saw_by"] = _sawBy', "_testMiss",
              "OffDeg(me, Killer())", "Seen.ClearTraces(me, k)", *(f'["{f}"] = ' for f in S.FIELDS)):
        assert s in seen, s
    assert "HitSaw();" in (PLUGIN / "TradeDrill.Follow.cs").read_text()
    late = (PLUGIN / "TradeDrill.Late.cs").read_text()
    assert "WatchSeen();" in late and "Concat(SeenFields())" in late and "ResetSeen();" in late
    assert "NoteShotPos(e.Userid);" in late.split("HookResult OnFire(")[1]
    assert "Game.Spotted" not in late.split("void Watch()")[1]
    probe = (PLUGIN / "Seen.cs").read_text()
    assert "Swing.SeesFrom(" in probe and "Swing.Clear(" in probe and "ViewOffset" in probe and "_broken = true" in probe
    assert "SeesFrom(feet with" in (PLUGIN / "Swing.cs").read_text()
