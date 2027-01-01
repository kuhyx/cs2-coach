// StrafeDrill judges the whole burst, not just the first shot (plan reports/review-plan-2026-12-19.md, P2:
// Mirage r7 and 411 r16 showed a still first shot, then a moving burst). His speed is read at every shot of
// the rep (OnFire); any one over the gun's limit ends the rep MOVING at once (since 0783991), a still or
// counter first shot included, so it counts in the gate's moving % like a moving first shot and never as a
// counter or a release. The row tells which shot it was: "shot_speeds" (his speed at each shot),
// "moving_shot_n" (the shot that ended the rep moving, 1 = the first; null: none) and "burst_moving" (the
// shots after the first over the limit, the name the peeks drill uses). The HUD's result line stays one
// word + one number (MOVING +12 u/s, over by at that shot; EARLY 30 ms if he was stopping): no new line (coach.strafeburst).
// Self-test: at an A-D spot that is not a close pistol one, a rep whose first shot was not moving has the
// bot playing me pushed sideways in the fight (TestPush) until one rep ended moving on a later shot
// ("test_burst" on its row; at most TestBurstTries reps).
using CounterStrikeSharp.API.Core;

namespace StrafeDrill;

public sealed partial class StrafeDrill
{
    readonly List<float> _shotSpeeds = new();  // his speed at each shot this rep

    const int TestBurstTries = 4;
    bool _testBurst, _testBursted;  // self-test: this rep is a burst rep; one ended moving on a later shot
    int _testBurstTries;

    void ResetBurst(Spot s)
    {
        _shotSpeeds.Clear();
        _testBurst = _d.Test && !_testBursted && _testBurstTries < TestBurstTries && !s.ClosePistol && !_fwd && !_tapRep;
    }

    /// <summary>Self-test, every fight tick: a burst rep whose first shot was not moving moves on.</summary>
    void TestBurstPush(CCSPlayerController me, Spot s, float t)
    {
        if (_testBurst && _shotSpeeds.Count > 0 && _stop != "moving") TestPush(me, s, t);
    }

    /// <summary>His shot (OnFire): its speed.</summary>
    void BurstShot(float speed) => _shotSpeeds.Add(speed);

    /// <summary>The row's burst fields; `moving`: the rep ended on a shot on the move (its last).</summary>
    IEnumerable<KeyValuePair<string, object?>> BurstRow(float limit, bool moving)
    {
        if (_testBurst && _shotSpeeds.Count > 0 && _stop != "moving") (_testBursted, _testBurstTries) = (_testBursted || moving && _shotSpeeds.Count > 1, _testBurstTries + 1);
        var row = new Dictionary<string, object?>
        {
            ["shot_speeds"] = _shotSpeeds.Select(v => Math.Round(v, 1)).ToList(),
            ["moving_shot_n"] = moving && _shotSpeeds.Count > 0 ? _shotSpeeds.Count : null,
            ["burst_moving"] = _shotSpeeds.Count > 0 ? _shotSpeeds.Skip(1).Count(v => v > limit) : null,
        };
        if (_d.Test) row["test_burst"] = _testBurst && _shotSpeeds.Count > 0 && _stop != "moving";
        return row;
    }
}
