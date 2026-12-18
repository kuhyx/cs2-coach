// The self-test's staged miss and late kill (tools/peekserver/e2e.py, session "test": true). The bot
// playing him trades 0.4-3.2 s after the killer starts to fight, too spread to land a kill inside the
// 2 s after a miss, so the e2e never played the late_kill path (TradeDrill.Late.cs). So the test's
// second rep is a sure miss: the bots stay stopped through its window (no fight); TestLateS after it
// the killer drops as his kill, the death event rewritten as the mate's is (TradeDrill.Death.cs), and
// OnDeath logs it as any late kill. The miss also brings its spot again at once (Progress.Next).
// The staged miss counts as unseen (Watch skips it, missed_unseen, no saw_s), so it brings the spot's hints
// (Progress.Record): the self-test's killers stand 150 u in view and the bot spots them in under HintSawS on
// every rep, so no real rep of the nearest spot, served first since the bands (coach.tradeband), brings one.
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Timers;

namespace TradeDrill;

public sealed partial class TradeDrill
{
    const float TestLateS = 0.5f;  // the staged late kill: this long after the miss

    bool _testMiss, _testKill;

    void LoadTest() => RegisterEventHandler<EventPlayerDeath>(OnTestKill, HookMode.Pre);

    /// <summary>At the cue: true for the test's second rep, the staged miss.</summary>
    bool TestMiss() => _testMiss = _d.Test && _progress is { } p && p.Tries.Sum() == 1;

    /// <summary>A rep ended: after the staged miss, the killer drops as his kill TestLateS later.</summary>
    void TestLate()
    {
        if (!_testMiss) return;
        _testMiss = false;
        AddTimer(TestLateS, () =>
        {
            if (_phase != Phase.Pause || Killer() is not { PawnIsAlive: true } k || _d.Me() == null) return;
            _d.Trace("self-test: the killer drops as a late kill");
            _testKill = true;
            k.CommitSuicide(false, true);
        }, TimerFlags.STOP_ON_MAPCHANGE);
    }

    HookResult OnTestKill(EventPlayerDeath e, GameEventInfo info)
    {
        if (!_testKill || !IsKiller(e.Userid) || _d.Me() is not { } me || Current is not { } s) return HookResult.Continue;
        _testKill = false;
        e.Attacker = me;
        e.Weapon = FeedWeapon(s.Me.Weapon);
        return HookResult.Changed;
    }
}
