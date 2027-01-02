"""The trigger clock (review 1797710777): coach.peektrigger, its report line and the plugin's rows."""
from __future__ import annotations

from pathlib import Path

from coach import peekbig, peekburst, peekearly, peekfirstoff, peekpool, peekrecent, peektest, peektrigger as T, review


def row(result: str = "won", s: float | None = 0.3, **kw: object) -> dict:
    return {"result": result, "won": result.startswith("won"), "counted": result == "won", "label": "A", "rep_gt": 10.0,
            "sight_gt": 11.0, "shot_gt": None if s is None else 11.0 + s, "trigger_s": s, "trigger_max_s": 0.45,
            "bot_first_shot_t": None, "t": 100} | kw


# the killer fired 0.4 s after his sight (rep_gt 10.0 + 1.4): his 0.62 s shot came 0.22 s after it
SLOW = row(T.WON_TRIG, 0.62, bot_first_shot_t=1.4)
STAGED = row(T.WON_TRIG, 0.2, test_trigger=True, trigger_max_s=T.TEST_SLOW_MAX_S)


def ok(reps: list[dict]) -> list[bool]:
    return [o for _, o in T.checks(reps)]


def test_rule_logged_and_staged() -> None:
    assert ok([row(), SLOW, STAGED, row("lost", 0.7, won=False)]) == [True, True, True]
    assert ok([row(), row(s=0.62), SLOW, STAGED])[1]  # the killer never fired: a plain win however slow
    assert ok([row(T.WON_TRIG, 0.62, counted=False)])[1] is False  # and never a slow one
    assert ok([row(), row(s=None, trigger_max_s=0.45, sight_gt=None)]) == [True, True, False]  # no sight: null, a plain win
    assert ok([row(), SLOW]) == [True, True, False]
    assert ok([]) == [False, False, False]


def test_the_bot_shooting_raises_the_limit() -> None:
    # the bot fired 0.9 s after his sight (rep_gt 10.0 + 1.9 = 11.9 against sight 11.0): a 0.62 s trigger is fast enough
    fast = row(s=0.62, bot_first_shot_t=1.9, trigger_max_s=0.9)
    assert ok([fast])[:2] == [True, True]
    assert ok([row(s=0.62, bot_first_shot_t=1.9)])[1] is False  # the limit was not raised: it logged 0.45
    assert ok([row(s=0.62, bot_first_shot_t=1.9, trigger_max_s=0.9, result=T.WON_TRIG, counted=False)])[1] is False
    assert ok([row(s=0.3, bot_first_shot_t=0.2, trigger_max_s=0.45)])[1] is True  # a quick bot: the floor


def test_a_slow_win_names_the_pre_aim_miss() -> None:
    def said(text: object, yaw: float | None, **kw: object) -> bool:
        return T.words([row(T.WON_TRIG, 0.59, hud_result=text, sight_dyaw=yaw, bot_first_shot_t=1.47) | kw])[0][1]

    assert said("LEFT 9°", 9.2) and said("RIGHT 6°", -5.6)  # review 1797866339: Topof Mid, Lower Tunnel
    assert said("LEFT 4°", 4.0) and said("LATE 0.12", 3.9) and said("LATE 0.12", -1.6) and said("LATE 0.12", None)
    assert said("LATE 0.00", None, bot_first_shot_t=None)  # the self-test's staged rep, the killer silent
    assert said("LATE 0.32", None, trigger_on="killer", killer_shot_gt=11.79)
    assert not said("LATE 0.59", None) and not said("LATE x", None) and not said("SLOW 0.59", None)
    assert said("LEFT 5°", 4.5) and said("LEFT 6°", 5.5)  # C# rounds a half up
    assert not said("LATE 0.12", 9.2) and not said("RIGHT 9°", 9.2) and not said("LEFT 7°", 9.2)
    assert not said("LEFT 9", 9.2) and not said("LEFT 0.59", 9.2) and not said("LEFT", 9.2) and not said(None, 9.2)
    assert not said("LEFT 4°", 3.9) and not said("SLOW 0.12", 0.0) and not said(None, 0.0)
    assert T.words([row(hud_result="HEAD 1/2", sight_dyaw=9.2)])[0][1]  # a fast win is judged elsewhere
    assert T.WORD in [n for n, _ in peekrecent.checks([SLOW])]
    assert not T.words([])[0][1]
    for text in ("LEFT 9°", "RIGHT 6°", "LATE 0.12"):
        assert peekbig.one_sentence(row(T.WON_TRIG, hud_result=text, hud_lines=1))


def test_the_plugin_says_it() -> None:
    cs = (Path(__file__).parents[1] / "plugins/PeekReplay/PeekReplay.Trigger.cs").read_text()
    assert f"const double SlowYawDeg = {T.YAW_DEG:g};" in cs
    assert '(y > 0 ? "LEFT" : "RIGHT")} of your crosshair: your shot {AfterHimS:0.00} s after his, not counted"' in cs
    assert '$"WON, your shot came {AfterHimS:0.00} s after his: not counted"' in cs and "first bullet: not" not in cs
    assert "(_botShotGt != null || _d.Test) && TriggerS is { } t && t > TriggerMax();" in cs


def test_bad_rows() -> None:
    assert ok([SLOW | {"trigger_s": 0.3}])[1] is False  # slow in the result, not in the numbers
    assert ok([SLOW | {"result": "won"}])[1] is False  # slow in the numbers, told won
    assert ok([SLOW | {"counted": True}])[1] is False
    assert ok([row() | {"test_trigger": False, "trigger_max_s": 0.45}])[1] is False  # not the self-test's limit
    assert ok([row() | {"test_trigger": False, "trigger_max_s": T.TEST_MAX_S}])[1] is True
    assert ok([row() | {"trigger_s": 0.9}])[0] is False  # not his shot less his sight
    assert ok([row() | {"trigger_s": None}])[0] is False  # null with a sight and a shot
    assert ok([row(s=None) | {"trigger_s": 0.3}])[0] is False  # a number with no shot
    assert ok([row() | {"trigger_s": -0.1}])[0] is False
    assert ok([row() | {"trigger_max_s": None}])[0] is False
    assert ok([{"result": "won"}])[0] is False  # no trigger_s key
    assert ok([STAGED | {"counted": True}])[2] is False
    assert ok([row(s=0.3, shot_gt=10.9)])[0] is False  # a shot before the sight logs 0, not -0.1 or 0.3
    assert ok([row(s=0.0, shot_gt=10.9)])[0] is True


def test_median_per_spot_and_the_report_line() -> None:
    rs = [row(s=0.58, label="5"), row(s=0.68, label="5"), row(s=0.64, label="5", result="lost", won=False),
          row(s=1.03, label="6"), row(s=1.08, label="6"), row(s=None, label="6"), row(s=2.0, label="6", result="timeout_afk"),
          row(s=0.5, label=None)]
    assert T.medians(rs) == {"5": 0.64, "6": 1.06, "": 0.5}
    assert T.medians([]) == {} and T.line({}) == ""
    assert T.line({"5": 0.64, "6": 1.06}) == "sight to first shot, median per spot: 6 1.06 s, 5 0.64 s"
    assert T.score(rs)["trigger_median_s"]["5"] == 0.64
    assert T.score(rs + [{"t": 1}], [(95, 105)])["trigger_median_s"]["6"] == 1.06
    assert T.score(rs, [(500, 600)]) == {"trigger_median_s": {}}
    assert peekburst.score(rs)["trigger_median_s"]["6"] == 1.06  # the drill's score carries it
    h = [{"drill": "peeks", "date": "2026-12-20", "rows": rs}, {"drill": "peeks", "date": "2026-12-21", "rows": []}]
    facts, _ = review.drill({"id": "peeks", "name": "Peeks"}, h, [])
    assert f"2026-12-20: {T.line(T.medians(rs))}" in facts
    assert not any(f.startswith("2026-12-21: sight") for f in facts)


def test_a_slow_win_is_a_miss_everywhere() -> None:
    assert T.WON_TRIG in review.FAIL
    assert peekpool.why([SLOW]) == "won with a slow trigger"
    assert peekpool.why([row(counted=False, head_first=False)]) == "won body first"
    assert T.STAGED in peektest.MANY_REPS


def test_a_first_shot_at_the_other_man_times_the_shot_at_the_killer() -> None:
    # review 1798832836, Connector: the first shot 0.42 s before the killer showed, at the other man
    at = row(s=0.6, shot_gt=10.58, killer_shot_gt=11.6, trigger_on="killer", first_target="other", early_s=None,
             shots=3, first_dist=600.0, first_off=None)
    assert ok([at])[0] and peekearly.checks([at])[0][1] and peekfirstoff._logged(at, 400.0)
    assert ok([at | {"killer_shot_gt": None, "trigger_s": None}])[0]  # no shot at the killer: null
    assert not ok([at | {"trigger_s": 0.0}])[0]
    assert not ok([row(first_target="other")])[0] and not ok([row(test_other=True)])[0]
    assert not peekearly.checks([at | {"early_s": 0.42}])[0][1]
    assert not peekfirstoff._logged(at | {"first_off": [1.0, 2.0]}, 400.0)


def test_the_plugin_times_the_shot_at_the_killer() -> None:
    plugin = Path(__file__).parents[1] / "plugins/PeekReplay"
    cs = (plugin / "PeekReplay.AtKiller.cs").read_text()
    assert "bool OnKiller => FirstAtOther || _d.Test && _otherPath != null;" in cs
    assert "KillerwardShot(me," in (plugin / "PeekReplay.FirstOff.cs").read_text()
    assert "TriggerShotGt is { } b" in (plugin / "PeekReplay.Trigger.cs").read_text()
