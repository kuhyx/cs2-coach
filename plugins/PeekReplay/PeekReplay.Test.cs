// PeekReplay's self-test laps (session "test": true; coach.peektest). Bots aim at the stomach, so the
// plugin tells some first hits head or body (TestHead) for the e2e to see lap 1 and lap 2's rules, and
// ends the session once every case it stages has been played (TestCovered), not on a fixed clock.
using DrillCore;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    /// <summary>Self-test only: bots aim at the stomach (no first hit of a bot in the e2e logs was on the
    /// head), so after a spot's body-first win (not counted) the bot playing me's next first hit there is
    /// told head, and that win clears it. After the first lap, a spot's first hit after its first
    /// head-first win in the lap is told body once, so the e2e sees a miss start its run again.
    /// The real drill always takes the hit's own group.</summary>
    bool TestHead(bool head)
    {
        if (!_d.Test || _progress is not { } p) return head;
        if (_testPush)
        {
            _d.Trace("self-test: the pushed rep's first hit is told head (a head-first win on the move)");
            return true;
        }
        if (TestBurstBody())
        {
            _d.Trace("self-test: the burst rep's first hit is told body (PeekReplay.Burst.cs)");
            return false;
        }
        if (p.Lap > 1 && p.Streak[p.Current] == 1 && _testBroke.Add((p.Lap, p.Current)))
        {
            _d.Trace("self-test: this first hit is told body (a miss after a head-first win in this lap)");
            return false;
        }
        if (_testFollow)
        {
            _d.Trace("self-test: the follow-up rep's first hit is told head (PeekReplay.Follow.cs)");
            return true;
        }
        if (p.Body[p.Current] == 0) return head;
        _d.Trace("self-test: this first hit is told head (the spot had a body-first win)");
        return true;
    }

    readonly HashSet<(int, int)> _testBroke = new();  // self-test: (lap, spot) whose run TestHead broke
    bool _testBodyWin;  // self-test: a body-first win, not counted, was played (its spot comes up again)
    readonly Dictionary<(int, int), int> _testAfterBroke = new();  // self-test: reps ended there since it broke
    bool _testHintRan;  // self-test: a hinted rep was played

    /// <summary>Self-test: every case it stages has been played, so its time is up (kuhy, 2026-12-18:
    /// "the entire thing should not take longer than 1 minute"; the clock, PLUGIN_MINUTES, is only a
    /// cap). The away rep, a body-first win, the pushed moving win, a no-hit spray, a pistol spam, a gun swap, a head
    /// hit not followed up, an exposed win, a burst on the move, an AWP miss held, a slow rep (Slow.cs), a hinted rep, and in a later lap a spot's head-first win,
    /// a miss after it (TestHead) and one more rep there (coach.peektest.laps).</summary>
    bool TestAll => _testAway == 2 && _testMoved && _testSprayed >= 0 && _testHintRan && _testBodyWin && _testSpammed && _testSwapped && _testFollowed && _testLated && _testExposed && _testBursted && _testStayed && _testOthered && _testEarlied && TestStaged && _testSlowed && _testStucked && _testOffed;  // every case but the lap ones (PeekReplay.Trigger.cs stages one rep once these are)

    bool TestCovered(int lap, int spot)
    {
        _testHintRan |= _hint;  // the rep that just ended was hinted (PeekReplay.Hint.cs)
        if (_testVoidRest) return _testVoided;  // PeekReplay.Chat.cs
        if (!_d.Test || !_testBroke.Contains((lap, spot))) return false;
        var n = _testAfterBroke[(lap, spot)] = _testAfterBroke.GetValueOrDefault((lap, spot)) + 1;
        _testRest |= n >= 2 && TestAll && _testAgain;  // everything else covered, and a later-lap rep after the break
        return _testRest && _testTrigged && TestVoidDone();
    }
}
