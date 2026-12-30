// Self-test staging of the bot off his crosshair (StrafeDrill.Toward.cs). It was left to chance: only a plain A-D spot
// under LongDist qualified, in the test map Long A (B Hole is parked unseen first), rarely drawn and with no place for
// the bot 4 times of 5, so about one run in three had no such rep. That failed its check, and the W check with it:
// TestHold kept the W block waiting for the rep until the session was complete. Now, once the other staged A-D checks
// came, a plain spot not dropped is played with the bot due off the crosshair (the long one too, not as a late rep),
// taking turns between them until one had its shot: a place for it depends on the spot and on his strafe side.
using DrillCore;

namespace StrafeDrill;

public sealed partial class StrafeDrill
{
    int _testTowardSpot = -1, _testTowardTries;  // self-test: the spot staged for it; reps staged so far
    bool _testTowardRep;                         // self-test: this rep is staged for it

    bool TestTowardHere() => _d.Test && !_testToward && _tally != null && _tally.Current == _testTowardSpot;

    /// <summary>Self-test, after TestUnseenGo (which keeps drawing the !skip spot until it is skipped): the next
    /// rep at a plain spot, staged.</summary>
    void TestTowardGo()
    {
        if (_d.Test && _testToward) TestWideGo();  // then a wide one (StrafeDrill.Wide.cs)
        if (!_d.Test || _testToward || _wBlock || _d.Session is not { } se || _tally == null) return;
        if (!_testBroke || !_testSeeded || !_testPeeked || _testUnseens < TestUnseenN) return;
        if (se.Spots.Select((x, i) => Drill<Session>.IsSkipMe(x.Label) && _tally.Weight(i) > 0).Any(left => left)) return;
        var plain = Enumerable.Range(0, se.Spots.Count)
            .Where(i => se.Spots[i] is { ClosePistol: false, Peek: null, Seed: null } && _tally.Weight(i) > 0).ToList();
        if (plain.Count == 0) return;
        _testTowardSpot = plain[^(1 + _testTowardTries++ % plain.Count)];  // the last first: the long one
        _tally.Go(_testTowardSpot);
    }
}
