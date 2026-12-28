"""coach.nadereview: the lineups drill's review numbers come from its rows, not gun first shots
(review 1797596074: 17 "first shots", 82.4 % still, on a drill that fires no gun)."""
from __future__ import annotations

from pathlib import Path
from unittest import mock

from test_sessionreview import REC, T0, env  # noqa: F401  (the fixture)

from coach import nadereview as N
from coach import sessionreview as S


def row(spot: int, first: bool, view: str, result: str, why: str | None = None, **k: object) -> dict:
    return {"t": T0 + spot, "spot": spot, "first": first, "view": view, "result": result,
            "landed": result == "landed", "why": why} | k


ROWS = [row(1, True, "blind", "missed", "3.7° up, 6.3° right, jump"),
        row(1, False, "hints", "landed"),
        row(2, True, "blind", "missed", "44.3° down, 9.8° left"),
        row(2, False, "blind", "landed"),
        row(3, True, "blind", "landed"),
        row(4, True, "call", "missed", "spot 40 off"),          # aim within 0.5 degrees: 0, 0
        row(6, True, "learn", "missed", "aim 3.9° higher, 1.1° left", shown=True, drift=[3.9, -0.4], placed={"ask": [-20, 0]}),  # since review 1797593309
        row(6, False, "learn", "landed", shown=True, drift=[0.2, -0.3], placed={"ask": [-20, 0]}),
        row(6, False, "learn", "landed", shown=True, drift="bad"),
        row(5, False, "blind", "missed", "no throw in 30 s", how="stuck"),  # never thrown
        {"event": "complete", "throws": 7, "spots": 5}, "junk"]


def test_throws_counts_blind_throws_and_the_misses_mean_aim() -> None:
    got = N.throws(ROWS)
    assert {k: got[k] for k in ("throws", "blind_first_throws", "blind_first_landed", "blind_throws", "blind_lands")} \
        == {"throws": 10, "blind_first_throws": 3, "blind_first_landed": 1, "blind_throws": 5, "blind_lands": 2}
    # the new wording ("aim 3.9° higher", a correction) reads as the old one ("3.7° up")
    assert (got["aimed_misses"], got["mean_dpitch"], got["mean_dyaw"]) == (4, round((3.7 - 44.3 + 3.9) / 4, 1), -1.2)
    assert "up" in got["sign"] and "right" in got["sign"] and "higher" in got["sign"]
    assert (got["exact_angle_throws"], got["drifted"], got["max_drift"]) == (2, 1, 3.9)
    assert "down" in got["drift_sign"] and "left" in got["drift_sign"]
    # a set's wrong lineup (coach.nadesets) is a miss: counted, its aim read after "you threw ..."
    wrong = N.throws([row(7, True, "blind", "wrong_lineup", "you threw MID DOORS, aim 2.0° higher")])
    assert (wrong["wrong_lineups"], wrong["aimed_misses"], wrong["mean_dpitch"], got["wrong_lineups"]) == (1, 1, 2.0, 0)
    assert got["bounced"] == {}
    voided = N.throws([row(4, False, "learn", "landed", shown=True, learn_void=True), row(4, False, "learn", "landed", shown=True)])
    assert (voided["learn_voids"], got["learn_voids"]) == (1, 0)
    # review 1797596074's wording ("aim 44° HIGHER, 10° more RIGHT"), and the row's own dpitch, dyaw first
    new = N.throws([row(9, True, "blind", "missed", "aim 44° HIGHER, 10° more RIGHT"),
                    row(9, False, "blind", "missed", "aim 3° LOWER", dpitch=-2.6, dyaw=0.3)])
    assert (new["aimed_misses"], new["mean_dpitch"], new["mean_dyaw"]) == (2, round((44 - 2.6) / 2, 1), round(10.3 / 2, 1))
    # back off the wall in front of him (the plugin's Bounce.cs): a miss, counted per lineup
    back = N.throws([row(8, True, "blind", "bounced", "17.2° down, jump", label="T Window", bounce_at=[1.0, 2.0, 3.0]),
                     row(8, False, "blind", "bounced", "", label="T Window"), row(9, True, "blind", "bounced", "")])
    assert (back["bounced"], back["aimed_misses"], back["mean_dpitch"]) == ({"T Window": 2, "9": 1}, 3, round(-17.2 / 3, 1))
    none = N.throws([row(1, True, "hints", "landed")])
    assert (none["aimed_misses"], none["mean_dpitch"], none["mean_dyaw"], none["blind_first_throws"]) == (0, None, None, 0)
    assert (none["exact_angle_throws"], none["drifted"], none["max_drift"]) == (0, 0, None)


def test_brief_reports_no_gun_first_shots_for_the_grenade_drill(env: Path) -> None:  # noqa: F811
    rec = REC | {"drill": "nades", "rows": ROWS, "evidence": {"wins": [[T0, T0 + 99]]}}
    firsts: list = []
    with mock.patch.object(S.inputs, "analyze_log_window") as an:
        b = S.brief(rec, firsts)
    an.assert_not_called()  # so the frames carry no first shot either
    assert (b["first_shots"], b["first_shots_note"], firsts) == (None, N.NOTE, [])
    assert b["throws"] == N.throws(ROWS)
    with mock.patch.object(S.inputs, "analyze_log_window", return_value={"moving_pct": 9}):
        assert "throws" not in S.brief(REC, [])  # a gun drill keeps its first shots
