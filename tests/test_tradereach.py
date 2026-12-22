"""Trade spots out of reach (review 1797710241340): coach.tradereach, its session plan and report line, the plugin's rows."""
from __future__ import annotations

import json
from pathlib import Path

from coach import history, review
from coach import tradedrill as T
from coach import tradereach as R
from coach.paths import ROOT

ME, KILLER = [1005.0, 2380.0, 27.5], [354.9, 1850.2, 95.8]


def spot(label: str, me: list[float] = ME, killer: list[float] = KILLER) -> dict:
    return {"label": f"Mate down at {label}", "me": {"weapon": "weapon_ak47", "pos": me}, "killer": {"pos": killer},
            "killer_dist": 500, "outcome": "missed"}


def row(label: str, mp: str = "de_dust2", me: list[float] = ME, **kw: object) -> dict:
    return {"event": R.EVENT, "map": mp, "spot": 2, "label": f"Mate down at {label}", "me": me, "killer": KILLER} | kw


def test_keep_drops_the_spots_out_of_reach_never_all() -> None:
    ss = [spot("Bombsite A"), spot("Long A", me=[1.0, 2.0, 3.0]), spot("Bombsite A", me=[9.0, 9.0, 9.0])]
    kept, plan = R.keep("de_dust2", ss, [row("Bombsite A", me=[1005.04, 2380.0, 27.5])])
    assert kept == ss[1:] and plan == {"out_of_reach": ["Bombsite A"]}  # same label, other feet: kept
    assert R.keep("de_mirage", ss, [row("Bombsite A")]) == (ss, {})  # another map's row
    assert R.keep("de_dust2", ss[:1], [row("Bombsite A")]) == (ss[:1], {})  # never every spot
    assert R.key("m", "l", [1, 2], None) == ("m", "l", None, None)
    assert R.keep("de_dust2", [{"label": "x"}, *ss], [row("Bombsite A")])[0][0] == {"label": "x"}  # no feet: kept


def test_past_reads_his_trade_sessions_not_probes(tmp_path: Path) -> None:
    recs = [{"drill": "trade", "rows": [row("Bombsite A"), row("Short Stairs", probe=True), {"result": "traded"}, "x"]},
            {"drill": "peeks", "rows": [row("Long A")]}, {"drill": "trade"}]
    history.HISTORY.write_text("".join(json.dumps(r) + "\n" for r in recs))
    assert [r["label"] for r in R.past()] == ["Mate down at Bombsite A"]


def rep(n: int, label: str, traded: bool = True) -> dict:
    return {"spot": n, "label": f"Mate down at {label}", "result": "traded" if traded else "missed", "traded": traded}


def test_a_spot_traded_in_its_session_is_in_reach(tmp_path: Path) -> None:
    """Review 1797865499: spots 2 and 3 logged no_trade_spot in that session and were traded 13 times each (350-480 u
    walked, past the 250 u search). Only the same session's traded rep with the spot number cancels a row."""
    stairs = {"me": [457.7, 2174.0, -128.8], "killer": [468.7, 2328.1, 96.4]}
    today = [row("Bombsite A", spot=2, me=[1005.0, 2380.0, 27.5]), row("Short Stairs", spot=3, **stairs),
             rep(2, "Bombsite A"), rep(3, "Short Stairs"), rep(1, "Long Doors")]
    other = [row("Long A", spot=2, me=[1.0, 2.0, 3.0]), rep(3, "Short Stairs"), rep(2, "Long A", traded=False)]
    history.HISTORY.write_text("".join(json.dumps({"drill": "trade", "rows": rs}) + "\n" for rs in (today, other)))
    assert [r["label"] for r in R.past()] == ["Mate down at Long A"]  # spot 2 traded in today's session only
    ss = [spot("Bombsite A"), spot("Short Stairs", **stairs), spot("Long A", me=[1.0, 2.0, 3.0])]
    assert R.keep("de_dust2", ss) == (ss[:2], {"out_of_reach": ["Long A"]})


def test_session_leaves_them_out_and_says_so(tmp_path: Path) -> None:
    T.spot_file("de_dust2", tmp_path).write_text(json.dumps([spot("Bombsite A"), spot("Long A", me=[1.0, 2.0, 3.0])]))
    s = T.session("de_dust2", folder=tmp_path, past=[row("Bombsite A")])
    assert [x["label"] for x in s["spots"]] == ["Mate down at Long A"] and s["plan"] == {"out_of_reach": ["Bombsite A"]}
    history.HISTORY.write_text(json.dumps({"drill": "trade", "rows": [row("Long A", me=[1.0, 2.0, 3.0])]}) + "\n")
    assert [x["label"] for x in T.session("de_dust2", folder=tmp_path)["spots"]] == ["Mate down at Bombsite A"]
    assert "plan" not in T.session("de_dust2", folder=tmp_path, past=[])


def test_the_report_line() -> None:
    h = [{"drill": "trade", "date": "2026-12-20", "evidence": {"plan": {"out_of_reach": ["Bombsite A", "Short Stairs"]}}},
         {"drill": "trade", "date": "2026-12-21", "evidence": {}}, {"drill": "trade"}]
    want = "2026-12-20: Bombsite A: killer out of reach, not drilled, Short Stairs: killer out of reach, not drilled"
    assert R.lines(h) == [want]
    facts, _ = review.drill({"id": "trade", "name": "Trade"}, h, [])
    assert want in facts


def test_self_test_check() -> None:
    probe = {"event": "swing_probe", "label": "Mate down at Short Stairs", "los_from_start": False, "swing_u": None}
    seen = {"event": "swing_probe", "label": "Mate down at Mid Doors", "los_from_start": False, "swing_u": 192}
    ok = [probe, seen, row("Short Stairs", spot=None, probe=True)]
    assert dict(R.checks(ok))[R.CHECK]
    assert not dict(R.checks([probe, seen]))[R.CHECK]  # its row missing
    assert not dict(R.checks([seen]))[R.CHECK]  # no probe out of reach: nothing proven
    assert not dict(R.checks([probe, row("Short Stairs", spot=None, probe=True, me=[1.0, 2.0])]))[R.CHECK]
    assert not dict(R.checks([probe, row("Short Stairs")]))[R.CHECK]  # not marked a probe
    assert R.CHECK in dict(T.test_checks(ok))  # among the trade drill's self-test checks


def test_the_plugin_logs_the_row_and_names_the_height() -> None:
    cs = (ROOT / "plugins" / "TradeDrill" / "TradeDrill.Reach.cs").read_text()
    assert '["event"] = "no_trade_spot"' in cs and '["probe"] = true' in cs and "l is { Los: false, U: null }" in cs
    assert '"killer_dz"' in cs and "AboveU = 64f" in cs and "killer ABOVE you: aim high" in cs
    swing = (ROOT / "plugins" / "TradeDrill" / "TradeDrill.Swing.cs").read_text()
    assert "NoReach(_look, s.Label, s.Me.Pos, s.Killer.Pos, _progress?.Current + 1)" in swing
    assert "NoReach(l, p.Label, p.Me, p.Killer, null)" in swing
    assert "SwingText(s) + HeightText(s)" in (ROOT / "plugins" / "TradeDrill" / "TradeDrill.Hint.cs").read_text()
    assert R.EVENT == "no_trade_spot"
