// XhairReplay's self-test only: a fight for certain. Two bots released at each other often walk out of each
// other's sight before one hits, and the rep times out: in 1 run of about 34 every rep did, so the e2e's "a fight
// followed (hits or a kill)" failed by luck (2026-12-23). So until a rep has had a hit or his death by the bot, a
// released rep's two bots stand still from the first tick his head is in sight, and shoot it out from there. Only
// their feet are held: the shots, hits and deaths are the game's own. After that fight the reps run free again.
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace XhairReplay;

public sealed partial class XhairReplay
{
    bool _testFought;  // self-test: a rep had a fight (a hot reload forgets it: one more stands)
    bool _testStand;   // self-test: this rep's two bots stand

    /// <summary>Self-test, each tick of a live rep: once the bot is released and his head is in sight, both stand.</summary>
    void TestStand(CCSPlayerController me, CCSPlayerController bot, bool sees)
    {
        if (!_d.Test || _testFought || _testStand || _phase != Phase.Fight || !sees) return;
        _testStand = true;
        Game.Freeze(me, true);
        Game.Freeze(bot, true);
        _d.Trace("self-test: no fight yet, both bots stand and shoot it out");
    }

    /// <summary>Self-test, a rep's result: whether it was a fight.</summary>
    void TestFought(string result) => _testFought |= _hits > 0 || result == "lost";

    /// <summary>The rep is over (or the plugin unloads): both walk again.</summary>
    void TestWalk()
    {
        if (!_testStand) return;
        _testStand = false;
        if (_d.Me() is { } me) Game.Freeze(me, false);
        if (_d.Bot() is { } bot) Game.Freeze(bot, false);
    }
}
