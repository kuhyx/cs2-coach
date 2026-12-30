// StrafeDrill's self-test pace (tools/peekserver/e2e.py --drill strafe): its 24 reps took 215-255 s
// of play, a quarter of it the 2.5 s pause after each rep, another the bot's random 0.3-3.5 s wait
// before he comes, 12 s for each staged unseen rep and half of the reps in a W block whose check
// needs one rep. In the self-test only (his own sessions keep every number): the pause is TestPauseS,
// he comes within TestAppearMaxS of the strafe, a staged unseen rep (StrafeDrill.Unseen.cs) times
// out TestUnseenFightS after his walk, at most TestWalkLeftS of the killer's path is left when he enters (a 3.8-4 s
// walk in is cut to the length of the short spots' 1.3 s walk, so the bot playing me still stands as long before the
// fight; the rep clock counts from there, so the fight after his arrival keeps its length), and the session is
// complete after the first W rep with an S tap and a first shot (coach/strafekinds.py's check), once the staged spray
// rep came too (StrafeDrill.Spray.cs): it is staged only after the late rep, and when that was this first W rep the
// session ended before it (e2e of 2026-12-30: no rep staged to spray, its check failed). For a spray rep still to come the
// laps are one more (often 2 reps are left then).
// The game also runs 4 times faster (host_timescale, coach.serverdrills.SelfTest): the same ticks, more a second,
// so the bot playing me strafes, stops and fights as before.
namespace StrafeDrill;

public sealed partial class StrafeDrill
{
    const float TestPauseS = 0.25f;       // the plugin only needs the next tick: the bots stand, then StartRep places them
    const float TestDelayS = 2f;          // the bots play this long after they are added, not DrillCore's 4 s (start and reload)
    const float TestAppearMaxS = 1.2f;    // two of the bot playing me's 0.6 s strafe flips
    const float TestUnseenFightS = 1.5f;  // the staged unseen rep: hidden all the way, nothing to wait for
    const float TestWalkLeftS = 1.3f;     // the most walk left when he enters (his own sessions: 70-100 % of it)

    /// <summary>The pause after a rep (his own length when the rhythm plays in it, StrafeDrill.Rhythm.cs).</summary>
    float RestS => _d.Test && !RhythmDue ? TestPauseS : PauseS;

    /// <summary>The latest he comes after the strafe (AppearMinS the earliest).</summary>
    float AppearTopS => _d.Test ? TestAppearMaxS : _fwd ? ForwardAppearMaxS : AppearMaxS;

    /// <summary>How long a rep runs after he appeared (plus his walk).</summary>
    float FightForS => (TestUnseen ? TestUnseenFightS : FightS) - (_d.Test ? _walkOff : 0f);

    /// <summary>Show: how far along the killer's path he enters, r the draw (0-1).</summary>
    float WalkOff(Spot s, double r) => Math.Max(s.Walk * 0.3f * (float)r, _d.Test ? s.Walk - TestWalkLeftS : 0f);

    bool _testWGood;  // self-test: a W rep with an S tap and a first shot came

    /// <summary>The staged spray rep came or its tries are spent (his own sessions: always true).</summary>
    bool TestSprayOver => !_d.Test || _testSprayed || _testSprayTries >= TestSprayTries;

    /// <summary>The laps the session ends at.</summary>
    int LapsNow(int laps) => laps > 0 && !TestSprayOver ? laps + 1 : laps;

    /// <summary>Self-test, at a rep's end (its row written, before ResetJudge): a W rep with an S tap and a first shot
    /// (taps > 0, stop set) is all the W block's check needs, so the session is complete, once the spray rep is over; a
    /// lost or blind one plays on.</summary>
    bool TestWCapped()
    {
        _testWGood |= _d.Test && _fwd && _taps > 0 && !string.IsNullOrEmpty(_stop);
        return _testWGood && TestSprayOver;
    }
}
