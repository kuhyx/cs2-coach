"""A long swing is no even peek (review 1797757861): coach.tradesight, its report line, the plugin's rows."""
from __future__ import annotations

from coach import review, tradecue, tradedrill, tradeframes, tradehint, tradeswing
from coach import tradesight as S
from coach.paths import ROOT


def row(result: str = "lost", **kw: object) -> dict:
    return {"result": result, "traded": result == "traded", "stage": 1, "los_from_start": True, "swing_u": 0,
            "moved_u": 0.0, "fight_s": 0.8, "from_sight": False, "trade_s": 5.0, "saw_s": 0.3, "saw_by": "trace",
            "killer_first_shot_s": None, "saw_pos": [1.0, 2.0, 3.0], "saw_view_off_deg": 9.5, "saw_traces_of_3": 3} | kw


def test_score_and_the_report_line() -> None:
    rs = [row("no_swing"), row("no_swing"), row("blind_fire"), row("traded")]
    assert S.score(rs) == {"no_swing": 2, "blind_fire": 1}
    g = tradedrill.score(rs)
    assert (g["no_swing"], g["blind_fire"]) == (2, 1)
    assert S.line(g) == "traded - % of full-speed reps; 2 never swung (no_swing), 1 shot before seeing him (blind_fire)"
    assert S.line({"traded_pct": 14.3, "blind_fire": 2}) == ("traded 14.3 % of full-speed reps; 0 never swung (no_swing), "
                                                             "2 shot before seeing him (blind_fire)")
    assert S.line({"traded_pct": 50.0, "no_swing": 0}) is None
    h = [{"drill": "trade", "date": "2026-12-20", "rows": [r | {"spot": 2, "label": "A"} for r in rs]}]
    facts, _ = review.drill({"id": "trade", "name": "Trade"}, h, [])
    assert f"2026-12-20: {S.line(g)}" in facts


def test_both_are_misses_everywhere() -> None:
    assert set(S.RESULTS) <= set(tradehint.TRIGGERS) and set(S.RESULTS) <= set(tradecue.NO_KILL)
    assert set(S.RESULTS) <= review.FAIL
    assert tradeframes.tier(row("no_swing"), None) == 0
    sight = tradeswing.sight([row("no_swing", spot=2, los_from_start=False, swing_u=226, saw_s=None)])
    assert sight[0]["unseen"] == 1


def test_window() -> None:
    assert S.window(226, 5.0) == 5.9 and S.window(100, 5.0) == 5.0 and S.window(0, 5.0) == 5.0
    assert S.window(None, 5.0) == 5.0 and S.window(True, 5.0) == 5.0


def test_the_clock_starts_at_mutual_sight() -> None:
    cs = (ROOT / "plugins" / "TradeDrill" / "TradeDrill.Sight.cs").read_text()
    for s in ("if (staged) Fight();", "if (!_clockOn && ClockDue && KillerSees()) Fight();",
              "Seen.HeadVisible(k, me) ?? true", "_killerShotS ??= SinceCue()", '["killer_first_shot_s"] = _killerShotS'):
        assert s in cs, s
    assert "if (_phase == Phase.Live) NoteKillerShot(e.Userid);" in (ROOT / "plugins" / "TradeDrill" / "TradeDrill.Late.cs").read_text()


def test_self_test_check() -> None:
    ok = [row(), row("missed_unseen", fight_s=None), row("traded", stage=0, fight_s=1.35, killer_first_shot_s=1.4),
          row("missed_unseen", los_from_start=False, swing_u=226, from_sight=True, trade_s=5.9, fight_s=None, moved_u=12.0),
          row("missed_unseen", stage=0, saw_s=None, saw_by=None, los_s=0.02, los_turn="RIGHT 90", fight_s=2.04)]
    assert S.checks(ok, 5.0)[0] == (S.LOGGED, True) and all(v for _, v in S.checks(ok, 5.0))
    for bad in ({"moved_u": None}, {"moved_u": -1}, {"from_sight": None}, {"fight_s": "x"}, {"trade_s": 5.9},
                {"from_sight": True}, {"fight_s": 0.5}, {"stage": 0}, {"saw_s": None}, {"saw_s": True}):
        assert not S.checks([row() | bad], 5.0)[0][1], bad
    assert not S.checks([row(fight_s=None)], 5.0)[0][1]  # no fight seen
    early = row(stage=0, fight_s=1.35, killer_first_shot_s=0.6)  # shot 0.3 s after saw_s: coach.tradekiller
    assert S.checks([early], 5.0)[0][1] and not S.checks([early], 5.0)[-1][1]
    assert not S.checks([], 5.0)[0][1]
    judged = dict(tradedrill.test_checks([row("no_swing")]))
    assert judged["every rep was judged"]


def test_the_plugin_names_them_in_place_of_the_result_line() -> None:
    cs = (ROOT / "plugins" / "TradeDrill" / "TradeDrill.Sight.cs").read_text()
    for s in ('NoSwing = "no_swing", BlindFire = "blind_fire"', "LongU = 100f", "PerU = 250f", "StillU = 50f",
              "Never swung: walk to the green ring", "Shot before you saw him: walk, then shoot",
              '["moved_u"]', '["fight_s"]', '["trade_s"]', '["from_sight"]', "_look is { Los: false, U: > LongU }"):
        assert s in cs, s
    main = (ROOT / "plugins" / "TradeDrill" / "TradeDrill.cs").read_text()
    for s in ("now - t > LiveS(ses)", "React(staged);", "result = Tapped(Sight(Moved(result)));", "_ => SightText(result)",
              "result is LostHit or BlindFire ? \"\" : StopText()"):
        assert s in main, s
    speed = (ROOT / "plugins" / "TradeDrill" / "TradeDrill.TestSpeed.cs").read_text()
    assert "_d.Test && _testMiss ? TestMissS : Window(ses)" in speed  # a staged miss ends early, his reps at the window
    late = (ROOT / "plugins" / "TradeDrill" / "TradeDrill.Late.cs").read_text()
    assert "Watched();" in late and "Concat(SightFields())" in late and "ResetSight();" in late
    assert '"no_swing" or "blind_fire"' in (ROOT / "plugins" / "TradeDrill" / "Model.cs").read_text()
