from pathlib import Path

from coach import tradedrill, tradetap as T

PLUGIN = Path(__file__).resolve().parent.parent / "plugins" / "TradeDrill"


def rep(result="traded", gap=None, far=True, **kw):
    held = far and gap is not None and gap < T.HELD_MS
    return {"result": result, "traded": result == "traded", "tap_far": far, "held": held, "tap_gap_ms": gap} | kw


def test_is_held():
    assert T.is_held(rep(gap=110))
    assert not T.is_held(rep(gap=T.HELD_MS))
    assert not T.is_held(rep(gap=90, far=False))  # a rifle, or a near spot
    assert not T.is_held(rep(gap=None))
    assert not T.is_held({"tap_far": True, "tap_gap_ms": True})  # a bool is no gap


def test_tap_score():
    rs = [rep(gap=100), rep(T.TRADED_HELD, gap=120), rep("lost", gap=110), rep("lost", gap=400), rep("lost", gap=90, far=False)]
    assert T.tap_score(rs) == {"held_reps": 3, "held_kills": 1, "held_losses": 1}
    assert T.tap_score([{"result": "lost"}]) == {"held_reps": 0, "held_kills": 0, "held_losses": 0}


def test_checks():
    good = [rep(gap=300), rep(T.TRADED_HELD, gap=110), rep("lost", gap=None, far=False)]
    assert T.checks(good) == [(T.CHECK, True)]
    assert T.checks([]) == [(T.CHECK, False)]
    assert T.checks(good[:1]) == [(T.CHECK, False)]  # no held kill
    assert T.checks(good + [rep(gap=100)]) == [(T.CHECK, False)]  # a held kill counted as a trade
    assert T.checks(good + [rep(T.TRADED_HELD, gap=110) | {"traded": True}]) == [(T.CHECK, False)]
    assert T.checks(good + [{"result": "lost"}]) == [(T.CHECK, False)]  # not logged
    assert T.checks(good + [rep("lost", gap=100) | {"held": False}]) == [(T.CHECK, False)]  # held says otherwise
    assert T.checks(good + [rep("lost", gap=100) | {"held": "yes"}]) == [(T.CHECK, False)]


def test_wired_into_the_drill():
    names = [n for n, _ in tradedrill.test_checks([rep()])]
    assert T.CHECK in names
    assert "held_reps" in tradedrill.score([rep()])
    assert tradedrill.__doc__ and T.TRADED_HELD in tradedrill.__doc__


def test_the_plugins_rule():
    cs = (PLUGIN / "TradeDrill.Tap.cs").read_text()
    assert f"TapFarU = {T.FAR_U:g}f;" in cs
    assert f"TapGapS = {T.HELD_MS / 1000:g}f;" in cs
    assert f'TradedHeld = "{T.TRADED_HELD}";' in cs
    assert "if (result != \"traded\" || !Held) return result;" in cs
    assert "Tapped(" in (PLUGIN / "TradeDrill.cs").read_text()
    late = (PLUGIN / "TradeDrill.Late.cs").read_text()
    assert "NoteTap();" in late and "ResetTap();" in late and ".Concat(TapRow())" in late
