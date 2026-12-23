// A spot where the duel never happens (review 1797772856: 4 of 35 reps, 11 %, were timeout_unseen, he never saw
// the bot: spot 2, peeks 36 at 2383 u, peeks 35, peeks 34). Every timeout added +2 weight (idea 1797508443-3), so
// those spots came up more often. Now a timeout_unseen adds nothing (Outcome.Bad: lost, moving, timeout_alive,
// unfinished, parked, released), and after UnseenN timeout_unseen reps in a row at one spot the spot is parked for
// the rest of the session (Tally: its weight 0, kept over a hot reload). Parking writes a row {"event":
// "spot_unseen", "spot", "label", "dist", "seed", "peek"} and one line on his console, so the seeding
// (coach.strafeseed, coach.strafeunseen) can fix its sight point. The HUD shows nothing extra (the rep's own
// "NO SHOT" sentence stays). Each rep row has "unseen_n": the spot's timeout_unseen reps in a row with this one.
// Since idea 1797861631-0 (StrafeDrill.Blocked.cs) a "blocked" rep counts in the run too (a seen rep still ends it:
// he does see the bot there); the console line and the row also give his place and the bot's, so it can be fixed.
// Self-test: after the peeks spot's check, a plain A-D spot is played UnseenN times with the bot kept out of sight
// ("test_unseen" on their rows), so it is parked and never drawn again.
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace StrafeDrill;

public sealed partial class Tally
{
    public const int UnseenN = 2;  // timeout_unseen or blocked reps in a row at one spot that park it

    /// <summary>The spot the last Record parked (UnseenN timeout_unseen reps in a row there); null: none.</summary>
    public int? Hidden { get; private set; }

    /// <summary>The spot's timeout_unseen and blocked reps in a row so far.</summary>
    public int UnseenRun(int spot) => spot >= 0 && spot < _unseen.Length ? _unseen[spot] : 0;

    /// <summary>Record, before the next spot is drawn: count the current spot's unseen run, park it at UnseenN
    /// (never the last spot left). A parked rep leaves the run as it was: the bot never showed (idea 1797861631-0).</summary>
    void Unseen(bool unseen, bool parked = false)
    {
        Hidden = null;
        _unseen[Current] = unseen ? _unseen[Current] + 1 : parked ? _unseen[Current] : 0;
        if (_unseen[Current] < UnseenN || _dropped.Contains(Current) || _dropped.Count + 1 >= _spots) return;
        _dropped.Add(Current);
        Hidden = Current;
    }
}

public sealed partial class StrafeDrill
{
    const int TestUnseenN = Tally.UnseenN;  // self-test: the staged unseen reps

    int _testUnseenSpot = -1, _testUnseens;  // self-test: the spot staged unseen; its staged reps played
    bool _testUnseenRep;  // self-test: the rep that just ended was staged

    /// <summary>Self-test: this rep keeps the bot out of his sight (OnTick hides it after each WalkIn).</summary>
    bool TestUnseen => _d.Test && _tally != null && _tally.Current == _testUnseenSpot && !_fwd && _testUnseens < TestUnseenN;

    IEnumerable<KeyValuePair<string, object?>> UnseenRow(string result)
    {
        _testUnseenRep = TestUnseen;
        return new Dictionary<string, object?>
        {
            ["unseen_n"] = result is "timeout_unseen" or BlockedResult ? _tally!.UnseenRun(_tally.Current) + 1 : 0,
            ["test_unseen"] = _testUnseenRep ? true : null,
        }.Concat(SightRow());  // StrafeDrill.Blocked.cs
    }

    /// <summary>After Tally.Record: a spot it parked gets its row and a console line.</summary>
    void SpotUnseen()
    {
        if (_testUnseenRep) _testUnseens++;
        if (_tally?.Hidden is not { } i || _d.Session is not { } se || i >= se.Spots.Count) return;
        var s = se.Spots[i];
        _d.Row(new Dictionary<string, object?>
        {
            ["event"] = "spot_unseen", ["spot"] = i + 1, ["label"] = s.Label, ["dist"] = s.Dist, ["seed"] = s.Seed, ["peek"] = s.Peek,
            ["me"] = s.Me.Pos, ["killer"] = s.Killer.Pos,
        });
        _d.Console($"spot {i + 1} {s.Label} dropped for this session: you never saw him there in {Tally.UnseenN} reps in a row ({s.Dist:0} u, {Where(s)})");
        _d.Trace($"spot {i + 1} dropped: unseen or blocked {Tally.UnseenN} in a row, {Where(s)}");
    }

    /// <summary>Self-test, after TestLeave: once the peeks spot was played in the A-D half, a plain spot
    /// (no close pistol, long, seed or peeks spot) TestUnseenN times, then the spot to !skip (DrillCore Skip.cs).</summary>
    void TestUnseenGo()
    {
        if (!_d.Test || !_testBroke || !_testPeeked || _wBlock || _d.Session is not { } se || _tally == null) return;
        if (_testUnseens >= TestUnseenN)
        {
            if (se.Spots.FindIndex(x => Drill<Session>.IsSkipMe(x.Label)) is var k and >= 0 && _tally.Weight(k) > 0) _tally.Go(k);
            return;
        }
        if (_testUnseenSpot < 0)
            _testUnseenSpot = se.Spots.FindIndex(x => !x.ClosePistol && x.Dist < LongDist && x.Seed == null && x.Peek == null);
        if (_testUnseenSpot >= 0 && _tally.Weight(_testUnseenSpot) > 0) _tally.Go(_testUnseenSpot);
    }

    /// <summary>Self-test, a staged rep: the bot back out of sight after WalkIn moved it.</summary>
    void TestHide(CCSPlayerController bot)
    {
        if (TestUnseen) Hide(bot);
    }
}
