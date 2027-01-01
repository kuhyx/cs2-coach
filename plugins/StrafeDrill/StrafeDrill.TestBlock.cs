// StrafeDrill's self-test, made to pass on its first run (the strafe e2e failed its first run on several ships,
// 2026-12-22: the close pistol streak, the DM seed, the unseen parking and the FINISH checks, all staged one after
// another in the A-D half). Four causes, four fixes:
// 1. At the close pistol spot the bot playing me often reached the fight and never fired, up to 10 reps in a row
//    (timeout_alive / timeout_unseen), so the streak never broke and nothing staged after it came. Now, once it has
//    been in the fight TestFireS with no shot, it fires one shot in its name (a weapon_fire event) while TestPush
//    still holds it over the limit: a moving shot, so the streak breaks in about 3 reps.
// 2. The W block began at rep 12 of 24 whether or not the A-D checks were done. Now it waits until they are
//    (TestDone), at most until 3/4 of the session's reps (of the spots not dropped, as the end counts them: with the
//    unseen and the !skip spot out, "complete" came before the W block), so the W block keeps at least a quarter.
// 3. The FINISH rep (StrafeDrill.Follow.cs) needs a first hit that leaves the bot alive, then a follow-up shot:
//    plain reps often ended with a one-shot kill, and only Long A and BDoors were staged for it. On a rep staged
//    for it the killer has TestToughHp (StrafeDrill.FollowTest.cs stages it at the follow-up shot).
//    That rep then ends lost right after the follow-up shot (EndRep), no longer by the bot playing me killing
//    itself: after that suicide its next rep was blind (timeout_unseen, no shot) 7 times in 16 (the bot e2e's
//    results on every test server), and in the W block, where the killer has a knife, it stayed blind to the end.
// 4. TestFire's fight: the bot slows under the limit to shoot by its own AI while TestPush still held its key, so
//    a "release" first shot had no up_ms (the near misses check). Under the limit it lets go of the key.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;

namespace StrafeDrill;

public sealed partial class StrafeDrill
{
    const float TestFireS = 1f;    // self-test, close pistol fight: no shot this long, the bot playing me fires
    const int TestToughHp = 1000;  // self-test, a FINISH rep: the killer's HP, so the first hit never kills

    float _testSpamRep = -1, _testSpamAt;  // self-test: the rep (its start) whose fight TestSpam is in; since when
    float _testFiredRep = -1;              // self-test: the rep a shot was fired in its name

    /// <summary>Self-test: every A-D check staged in the first half came (StrafeDrill.Streak.cs, Unseen.cs, Burst.cs, Follow.cs).</summary>
    bool TestDone => _testAway >= 2 && _testBroke && _testLong && _testSeeded && _testPeeked && _testUnseens >= TestUnseenN
        && (_testBursted || _testBurstTries >= TestBurstTries) && _testFollowed && _testToward && TestWideDone;

    /// <summary>Self-test: the W block waits for TestDone, at most until 3/4 of the session's reps (Block).</summary>
    bool TestHold => _d.Test && _tally != null && _d.Session is { Laps: > 0 } se
        && _tally.Reps < se.Laps * _tally.Playable * 3 / 4 && !TestDone;  // the laps Done counts

    /// <summary>Self-test, TestSpam (a close pistol fight): no shot of its own TestFireS in, one moving shot in its name.</summary>
    void TestFire(CCSPlayerController me, Spot s, float now)
    {
        if (_testSpamRep != _repStart) (_testSpamRep, _testSpamAt) = (_repStart, now);
        if (_hist.Count > 0 && _hist.Last().V <= s.Limit)  // under the limit (its own stop to shoot): its key let go
        {
            KeyUp(0, now);
            _keys = _testKeys = 0;
        }
        if (TestEarly(me, s, now)) return;  // StrafeDrill.EarlyTest.cs
        if (_speed != null || _testFiredRep == _repStart || now - _testSpamAt < TestFireS) return;
        _testFiredRep = _repStart;
        _d.Trace($"test: no shot {TestFireS:0.0} s into the fight, the bot playing me fires one on the move");
        var e = new EventWeaponFire(true) { Weapon = s.Me.Weapon };
        e.Userid = me;
        e.FireEvent(false);
    }

    /// <summary>Self-test, Show: a rep that may be staged to end unfinished at its follow-up shot (TestFollowHere;
    /// a DM seed or peeks rep once its own check came, never one that may be the late rep) gets a killer the first
    /// hit cannot kill.</summary>
    void TestTough(CCSPlayerController bot, Spot s)
    {
        var late = !_testLated && _testLateTries < TestLateTries && s.Dist >= LongDist;  // it may still be the late rep
        if (!TestFollowHere() || late || (s.Seed != null && !_testSeeded) || (s.CounterOnly && !_testPeeked)) return;
        if (bot.PlayerPawn.Value is not { } pawn) return;
        pawn.Health = TestToughHp;
        Utilities.SetStateChanged(pawn, "CBaseEntity", "m_iHealth");
    }
}
