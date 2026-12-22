// StrafeFlow: a late tap is timed too (review 1797861550: a late tap was judged at the tap itself, so
// release_ms was null on all 38 of them and stop_ms only repeated the gap; the rows could not show how
// much slower a 62 ms gap stops him than a 16 ms one, nor his speed at the tap, as cue_speed holds the
// run's peak). Builds on idea 1797611987-0 (late_tap) and idea 1797611987-1 (the gap).
// A late tap is still late_tap, streak 0, stop_ms the run key's release to the tap, but its row is
// written once he is under the limit (or LateS after the tap, still over: under_ms null). Its row adds:
//   tap_v     his speed at the tap, u/s (null on any other row)
//   under_ms  the run key's release to under the limit, ms (null on any other row); release_ms stays
//             null on a late tap, so the taps' release median (coach.strafeflowgap) keeps its meaning
// HUD budget: no new text. The one sentence is the usual "LATE N" (the gap, Gap.cs Words), shown when he is under.
namespace StrafeFlow;

public sealed partial class StrafeFlow
{
    float? _lateAt;     // his late tap's time while it waits for him under the limit (stale once _counterAt moves on)
    float? _lateStopS;  // its stop_ms: the run key's release to the tap
    float _tapV;        // his speed at the tap
    int? _underMs;      // the judged late tap's release to under the limit (null: not under by LateS)

    /// <summary>His counter tap after he had slowed under AtSpeed x Top: late_tap, judged once he is under.</summary>
    void LateTap(Session s, float now, float v)
    {
        _phase = Phase.Stop;
        _dir = _run;
        _stopAt = _releaseAt ?? now;
        _counterAt = _lateAt = now;
        _underAt = null;
        _cueSpeed = _peak;  // the stop began at speed, when he let go: in sync
        _lateStopS = _releaseAt is { } r ? now - r : null;
        _tapV = v;
        LateWait(s, now, v);  // under at the tap already: judged now
    }

    /// <summary>A late tap waiting: judged when he is under the limit, or LateS after the tap. False: none waits.</summary>
    bool LateWait(Session s, float now, float v)
    {
        if (_lateAt is not { } t || t != _counterAt) return false;
        var under = v <= s.Limit;
        if (!under && now - t <= LateS) return true;
        _lateAt = null;
        _underMs = under && _releaseAt is { } r ? (int)Math.Round((now - r) * 1000) : null;
        Judge(s, now, "late_tap", _lateStopS);
        return true;
    }

    /// <summary>A self row's late-tap timing: tap_v and under_ms on a late_tap, null on the rest.</summary>
    void LateRow(Dictionary<string, object?> row)
    {
        var late = row["result"] is "late_tap";
        row["tap_v"] = late ? (int)Math.Round(_tapV) : null;
        row["under_ms"] = late ? _underMs : null;
    }
}
