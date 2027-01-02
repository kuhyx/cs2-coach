// The self-test's staged miss and late kill (tools/peekserver/e2e.py, session "test": true). The bot
// playing him trades 0.4-3.2 s after the killer starts to fight, too spread to land a kill inside the
// 2 s after a miss, so the e2e never played the late_kill path (TradeDrill.Late.cs). So the test's
// second rep (and one in lap 2) is a sure miss (the third is played looking away, TestAim.cs): the bots stay stopped through its window (no fight); TestLateS after it
// the killer drops as his kill, the death event rewritten as the mate's is (TradeDrill.Death.cs), and
// OnDeath logs it as any late kill. The miss also brings its spot again at once (Progress.Next).
// The staged miss counts as unseen (Watch skips it, missed_unseen, no saw_s), so it brings the spot's hints
// (Progress.Record): the self-test's killers stand 150 u in view and the bot spots them in under HintSawS on
// every rep, so no real rep of the nearest spot, served first since the bands (coach.tradeband), brings one.
// Laps (Model.Lap.cs, coach.tradelap): the test parks a spot after 3 reps of a lap (park_reps, coach.tradepark,
// Model.Park.cs), so the two misses and one more rep park the second spot, and lap 2 opens with it (1 of 3
// traded, under 60 %); there the rep after its first trade is a sure miss too (a run starts again), so its third rep
// parks it again; the session ends "timeup" once a slow kill of lap 3 or later and its spot's repeat
// were played (Master.cs, TestCovered).
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Timers;

namespace TradeDrill;

public sealed partial class TradeDrill
{
    const float TestLateS = 0.3f;  // the staged late kill: this long after the miss

    bool _testMiss, _testKill, _testBroke, _testAway;

    void LoadTest() => RegisterEventHandler<EventPlayerDeath>(OnTestKill, HookMode.Pre);

    /// <summary>At the cue: true for a staged miss, the test's second rep and once in lap 2 the rep after
    /// a trade there.</summary>
    bool TestMiss()
    {
        if (!_d.Test || _progress is not { } p) return _testAway = _testMiss = false;
        p.Forced = 3;  // the pushed rep and the two staged here: not for the win's gate (Model.Won.cs)
        var broke = p.Lap == 2 && p.Streak[p.Current] == 1 && !_testBroke;
        _testBroke |= broke;
        _testAway = p.Lap == 1 && p.Tries.Sum() == 2;  // its knife rep: looking away, a fought miss (Seen.cs)
        return _testMiss = p.Lap == 1 ? p.Tries.Sum() == 1 : broke;
    }

    /// <summary>A rep ended: in the self-test, the repeat of a slow kill from lap 3 on ends it (its time is up), once
    /// won: every loss to the full-speed killer counts for the gate, and two left the bot at 7 of 12 (2027-01-02).</summary>
    bool TestCovered() => _d.Test && _progress!.Lap >= 3 && _testRepeated && _progress.HasWon();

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
        e.Weapon = FeedWeapon(Gun(s));
        return HookResult.Changed;
    }
}
