// His open peeks spots (idea 1797601701-3, coach.strafepeek): the spot's "peek" label and "counter_only".
// A stop there counts as a counter-strafe only when the other key was pressed within PeekCounterS of his
// letting go of his key, and within CounterS of the shot as everywhere (StrafeDrill.Counter.cs). A release at the
// first shot, however fast he slowed, fails the rep: a win becomes "released" (bad, not won, not clean).
// HUD: no new line; a release shows the existing "RELEASED" word (a late tap "LATE <ms> ms", StrafeDrill.Late.cs). The row has "peek" and "counter_only".

namespace StrafeDrill;

public sealed partial class StrafeDrill
{
    const float PeekCounterS = 0.08f;

    /// <summary>The other key's press was within PeekCounterS of the release of his way's key.</summary>
    bool PeekCounter() => _tapAt is { } t && _upAt is { } u && MathF.Abs(t - u) <= PeekCounterS;

    /// <summary>A win after a release at a counter-only spot, or with the bot off the crosshair, is a "released" rep.</summary>
    string PeekReleased(Spot s, string result) =>
        (s.CounterOnly && _stop is "release" or "late" || _towardRep && NoTap) && result is "won" or "prefire" or "trade" ? "released" : result;

    /// <summary>Bot off the crosshair: also a shot from standing still without a tap as he let go (else
    /// releasing, waiting and then aiming would win it); a tap then a slow flick stays a win.</summary>
    bool NoTap => _stop is "release" or "late" || _stop == "still" && !PeekCounter();

    IEnumerable<KeyValuePair<string, object?>> PeekRow(Spot s) => new Dictionary<string, object?>
    {
        ["peek"] = s.Peek, ["counter_only"] = s.CounterOnly,
    };

    bool _testPeeked;  // self-test: a peeks spot was played

    /// <summary>Self-test: go to the peeks spot once.</summary>
    void TestPeek(Session session)
    {
        if (!_testPeeked && session.Spots.FindIndex(x => x.Peek != null) is var p and >= 0 && _tally!.Weight(p) > 0) _tally.Go(p);
    }
}
