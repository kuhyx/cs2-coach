"""StrafeDrill's self-test pace (StrafeDrill.TestSpeed.cs): faster only with _d.Test, his sessions unchanged."""
import re
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent / "plugins" / "StrafeDrill"


def _src(name: str) -> str:
    return (PLUGIN / name).read_text()


def test_live_numbers_kept():
    main = _src("StrafeDrill.cs")
    for const in ("const float FightS = 6f;", "const float PauseS = 2.5f;", "AppearMinS = 0.3f, AppearMaxS = 3.5f;"):
        assert const in main
    assert "const float ForwardAppearMaxS = 1.5f;" in _src("StrafeDrill.Forward.cs")


def test_test_only():
    speed = _src("StrafeDrill.TestSpeed.cs")
    assert "float RestS => _d.Test && !RhythmDue ? TestPauseS : PauseS;" in speed
    assert "float AppearTopS => _d.Test ? TestAppearMaxS : _fwd ? ForwardAppearMaxS : AppearMaxS;" in speed
    assert "float FightForS => (TestUnseen ? TestUnseenFightS : FightS) - (_d.Test ? _walkOff : 0f);" in speed  # TestUnseen holds _d.Test
    # the session ends at the first W rep that passes coach/strafekinds.py's check, an S tap and a first shot, but never
    # before the staged spray rep, which waits for the late rep (that one was the first W rep: no spray rep came)
    assert "_testWGood |= _d.Test && _fwd && _taps > 0 && !string.IsNullOrEmpty(_stop);" in speed
    assert "return _testWGood && TestSprayOver;" in speed
    assert "bool TestSprayOver => !_d.Test || _testSprayed || _testSprayTries >= TestSprayTries;" in speed
    assert "int LapsNow(int laps) => laps > 0 && !TestSprayOver ? laps + 1 : laps;" in speed  # his sessions: laps
    assert "_d.Test &&" in re.search(r"bool TestUnseen => [^;]+;", _src("StrafeDrill.Unseen.cs")).group(0)


def test_wired():
    main, judge = _src("StrafeDrill.cs"), _src("StrafeDrill.Judge.cs")
    assert "now - shown > FightForS + s.Walk)" in main
    assert "(AppearTopS - AppearMinS)" in main
    assert "_tally.Done(LapsNow(session.Laps)) || TestWCapped()" in judge
    assert "Later(RestS);" in judge and "Later(PauseS)" not in judge
    assert "TestDelay = TestDelayS," in main  # DrillCore reads it only on a test session (Drill.StartTest)


def test_cue_times_only_its_tap():
    """A tick of an earlier tap is not timed to the shot (e2e: tap 203 ms, tick 2000 ms before a moving shot)."""
    assert "_cueAt is { } c && _cuedTap == _tapAt ?" in _src("StrafeDrill.Cue.cs")
    assert "_cueAt = null;  // not played" in _src("StrafeDrill.Cue.cs")  # a tick that did not play leaves none to time


def test_walk_in_cut_in_the_self_test_only():
    """The self-test enters with at most 1.3 s of the killer's path left, his sessions 0-30 % along as before; the fight keeps FightS."""
    speed, bot = _src("StrafeDrill.TestSpeed.cs"), _src("StrafeDrill.Bot.cs")
    assert "const float TestWalkLeftS = 1.3f;" in speed
    assert "Math.Max(s.Walk * 0.3f * (float)r, _d.Test ? s.Walk - TestWalkLeftS : 0f)" in speed
    assert "- (_d.Test ? _walkOff : 0f);" in speed
    assert "_walkOff = WalkOff(s, _rng.NextDouble());" in bot
