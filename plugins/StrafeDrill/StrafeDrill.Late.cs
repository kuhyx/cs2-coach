// A late counter (idea 1797772856-1): on released reps the median time from his last tap to the shot was 300 ms,
// five shots came 156 to 209 ms after it, and "RELEASED" told him he didn't tap when he did. A release whose other
// key went down (while fast, Sample's _tapAt) more than CounterS but at most LateS before the shot is "late": the
// HUD's one sentence says "LATE 190 ms" in place of "RELEASED" (no new line, one word and one number), the row has
// "late_ms" (null unless the stop is late: a later moving shot or TooSoon overrules it). The gate is not loosened: a
// late stop counts as a release (Outcome, stood, a peeks spot's "released", coach/strafelate.py), never as a counter.
// Only a real tap is late (idea 1798650060-3, StrafeDrill.Released.cs): a change of direction 487 ms before the shot is not.
namespace StrafeDrill;

public sealed partial class StrafeDrill
{
    const float LateS = 0.5f;  // the other key tapped this long before the shot at most: late, not released

    double? _lateMs;  // a late stop: ms from his tap to the shot

    void ResetLate()
    {
        _lateMs = _releasedMs = null;
        _realTap = null;
        ResetTestLate();  // StrafeDrill.LateTest.cs
    }

    /// <summary>A release with a real tap CounterS to LateS before the shot is "late"; any other stop stays.</summary>
    string Late(string stop, float now)
    {
        if (stop != "release" || _realTap != true || _tapAt is not { } t || now - t <= CounterS || now - t > LateS) return stop;
        _lateMs = Math.Round((now - t) * 1000);
        return "late";
    }

    IEnumerable<KeyValuePair<string, object?>> LateRow(string result) => new Dictionary<string, object?> { ["late_ms"] = _stop == "late" ? _lateMs : null, ["real_tap"] = _realTap }.Concat(TestLateRow(result));
}
