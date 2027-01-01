"""Seen means a head trace or a hit, not Game.Spotted (review 1797711430): coach.tradeseen and the plugin's sources."""
from __future__ import annotations

from coach import tradedrill, tradekiller, tradesight
from coach import tradeseen as S
from coach.paths import ROOT

PLUGIN = ROOT / "plugins" / "TradeDrill"


def row(**kw: object) -> dict:
    return {"result": "lost", "saw_s": 0.8, "saw_by": "trace", "my_hits": 0, "saw_pos": [1.0, -2.5, 3],
            "saw_view_off_deg": 12.5, "saw_traces_of_3": 2, "first_shot_s": 1.9, "shot_pos": [90.0, -2.5, 3]} | kw


AWAY = row(result="missed_unseen", saw_s=None, saw_by=None, los_s=0.02, los_turn="RIGHT 90", fight_s=2.04,
           saw_view_off_deg=90.0, first_shot_s=None, shot_pos=None)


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
    assert S.checks([row(), row(saw_by="hit", my_hits=1), AWAY]) == [(S.CHECK, True), (S.WHERE, True), (S.SCREEN, True)]
    assert S.checks([row(saw_by="spotted")])[0] == (S.CHECK, False)   # no trace or hit sight at all
    assert S.checks([row(), row(saw_by="x")])[0] == (S.CHECK, False) and S.checks([]) == [(S.CHECK, False), (S.WHERE, False), (S.SCREEN, False)]
    assert S.checks([row(), row(saw_pos=None)])[:2] == [(S.CHECK, True), (S.WHERE, False)]
    assert S.checks([row(), row()])[2] == (S.SCREEN, False)   # older rows: no los_s, no rep looked away
    assert S.CHECK in [c for c, _ in tradesight.checks([row()], 5.0)]
    assert "saw_by" in tradedrill.TEST_FIELDS


def test_line_and_screen() -> None:
    assert S.where(AWAY) and S.where(AWAY | {"saw_traces_of_3": None}) and not S.where(AWAY | {"saw_traces_of_3": 1})
    assert not S.where(AWAY | {"saw_pos": None}) and S.fine(AWAY)
    assert S.opened(AWAY) == 0.02 and S.opened(row()) == 0.8
    assert S.clock(AWAY) == 1.02 and S.clock(row()) == 0.8 and S.clock(row(los_s=0.1, saw_s=2.0)) == 1.1
    assert S.clock(row(saw_s=None)) is None and S.clock(row(los_s=None, saw_s=None)) is None
    assert S.screen(AWAY) and S.away(AWAY)
    on = row(los_s=0.8, los_turn=None)
    late = row(los_s=0.2, los_turn="LEFT 55")                    # turned to him later
    assert S.screen(on) and S.screen(late) and S.screen(row(los_s=None, los_turn=None, saw_s=None))
    assert not S.away(on) and not S.away(AWAY | {"fight_s": None}) and not S.away(AWAY | {"fight_s": 1.5})
    assert S.away(AWAY | {"stage": 1, "fight_s": 1.5})  # a spot begun at full speed (coach.tradefast)
    assert S.screen(row())                                       # an older row
    for bad in (row(los_s=0.8), row(los_s=0.2, los_turn=None), row(los_s=None, los_turn=None),
                row(los_s=1.5, los_turn="LEFT 55"), late | {"los_turn": "55"}, late | {"los_s": "x"},
                AWAY | {"result": "lost"}):
        assert not S.screen(bad), bad


def test_killer_waits_after_the_clock() -> None:
    away = AWAY | {"stage": 0, "killer_first_shot_s": 2.1}
    assert tradekiller.waited(away) and not tradekiller.waited(away | {"killer_first_shot_s": 1.5})
    assert not tradekiller.waited(away | {"los_s": None})        # a shot with neither
    sight = away | {"moved_u": 0, "from_sight": False, "trade_s": 5.0}
    assert tradesight.fine(sight, 5.0) and not tradesight.fine(sight | {"fight_s": 1.5}, 5.0)


def test_plugin_sources() -> None:
    seen = (PLUGIN / "TradeDrill.Seen.cs").read_text()
    for s in ("Seen.HeadVisible(me, k)", "trace ?? Game.Spotted(k, me)", '"spotted" : "trace"', 'NoteSaw("hit")',
              "if (Turn(me, k) == null) NoteSaw(", "ScreenYawDeg = 50f, ScreenPitchDeg = 30f", f"TurnS = {S.TURN_S:g}f",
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
