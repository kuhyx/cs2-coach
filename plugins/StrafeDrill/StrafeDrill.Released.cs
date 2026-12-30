// RELEASED when his last tap was not the stop (idea 1798650060-3): review 1798650060 had 10 of 45 main reps where the ms
// on the HUD was no stopping tap but his last A-D change of direction ("STILL 1330 ms": really let go 643 ms before the
// shot, no tap), so the number hid the fault. A tap is a real one only within PeekCounterS of letting go (PeekCounter,
// StrafeDrill.Peek.cs), read at the first shot, as later keys are not its own. Only a real tap is STILL <ms> or LATE <ms>
// (StrafeDrill.Still.cs, .Late.cs); without one the sentence says "RELEASED 643 ms", letting go to the shot (up_ms).
// It REPLACES that sentence, one word and one number. COUNTER keeps its own rule (StrafeDrill.Counter.cs).
// The row's "real_tap" is null with no shot, or when it can't be told: he let go over TapGraceS after he was already slow
// (a nudge after the stop: his key log, 1798650060, had a real tap 777 ms and a nudge let go 277 ms before the shot), so
// that let-go was not the stop either and the word stands alone. A stop that is no longer "late" is a "release", which the gate and the wins count alike.
namespace StrafeDrill;

public sealed partial class StrafeDrill
{
    bool? _realTap;  // the first shot's last tap was his stop
    double? _releasedMs;  // no real tap: ms from letting go to the shot (null: he held his key)

    /// <summary>StopKind, the first shot, after LetGo.</summary>
    void HowStopped()
    {
        _realTap = PeekCounter() ? true : _tapAt == null || _upAt - _fastAt <= TapGraceS ? false : null;
        _releasedMs = _realTap == false ? _upMs : null;
    }

    /// <summary>A release's or still stop's sentence without a real tap; null: the usual one.</summary>
    string? ReleasedHud(bool? moving) =>
        moving == false && _stop is "release" or "still" && _releasedMs is { } ms ? $"RELEASED {ms:0} ms" : null;
}
