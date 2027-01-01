// PeekReplay: a bot that never shows up is no "timeout_afk" (review 1797684756: spot 9 lap 1 and spot 5 lap 2
// timed out with the killer held back by the leash 647 and 653 ticks, never seen, and were logged as him being
// AFK; he was playing and asked in chat what to shoot at). A rep that times out with the killer's head never
// seen by him (the row's "sight_gt" null: the head trace, not the spotted marks, which can be left over from
// the rep before, Marks.cs), the killer pulled back more than StuckTicks times (Leash.cs) and
// input from him in the rep (a key or a turn of his view) is "bot_stuck": not a try of the spot (coach.peekpool.AWAY,
// as timeout_afk), the same spot again with the killer back at his match start, told "Bot stuck, rep again" in the
// result line's place. timeout_afk stays for a rep with no input from him (or the scoreboard held). The row's
// "gave_input" says which (LeashRow). Self-test: the rep after the slow one holds the killer at his start
// (PathT, KillerAt), counts each tick as a pull and has the bot playing me hold W: it ends bot_stuck.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    const string BotStuck = "bot_stuck";
    const int StuckTicks = 200;      // killer pulled back more often than this in a rep he never saw him in: stuck
    bool _gave;                      // he gave input (a key or a turn) since this rep began
    bool _stuck;                     // this rep ended bot_stuck (its flash has no first-shot line)
    bool _testStuck, _testStucked;   // self-test: this rep is the staged stuck one; one ended bot_stuck

    /// <summary>A new rep (RepAway): nothing from him yet; the self-test stages it once the slow rep is done.</summary>
    void ResetStuck()
    {
        _gave = _stuck = false;
        ClearMarks();  // PeekReplay.Marks.cs
        ResetOff();  // PeekReplay.Off.cs
        _testStuck = _d.Test && _testSlowed && !_testStucked;
    }

    /// <summary>Every tick (Watch): a key or a turn after the rep began is input; the staged rep's tick is a pull.</summary>
    void StuckWatch(PlayerButtons keys, bool turned, float now)
    {
        if (now >= _settleUntil && ((keys & ~PlayerButtons.Scoreboard) != 0 || turned)) _gave = true;
        if (!_testStuck || _phase != Phase.Replay) return;
        _leashed++;
        TestStaleMark(now);  // PeekReplay.Marks.cs
    }

    /// <summary>A rep that ran out: bot_stuck if the killer's head never showed, who was held back, while he played.</summary>
    string? StuckTimeout()
    {
        if (_sightGt != null || !_gave || _leashed <= StuckTicks) return null;
        _testStucked |= _testStuck;
        _stuck = true;
        return BotStuck;
    }

    /// <summary>A result that is no try of the spot: he was away, or the bot never came.</summary>
    static bool NoTry(string result) => result is Afk or BotStuck or OffScript;

    /// <summary>The self-test's away step is the first rep's alone.</summary>
    void TestAwayEnd(string result)
    {
        if (_d.Test && result == Afk) _testAway = 1;
    }
}
