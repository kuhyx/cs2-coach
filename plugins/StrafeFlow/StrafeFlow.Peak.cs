// StrafeFlow: at his own pace a late tap is told by the gap, not by his speed at the tap alone, and a
// stop needs a run that peaked at SyncPeak x Top (review 1797772732: stop 1 had a gap of 0 ms, the
// roll wanted, but was LATE TAP because its run peaked at exactly 172 u/s = AtSpeed 0.8 x 215, so any
// slowing put it under the line; builds on idea 1797611987-0, late_tap).
//   a tap under AtSpeed x Top whose counter key went down within GapGreenMs of the run key going up,
//   or before it (Rolled), is a tap: judged clean or slow as usual (_cueSpeed = the run's peak, so in sync)
//   a run that peaked from AtSpeed up to under SyncPeak x Top (172-182 u/s for the AK) is a short run,
//   tapped or let go: not judged, not counted toward the session's stops (Saved.Short, the row's "short")
// HUD budget: no new text. A rolled tap shows the usual "CLEAN · gap N ms" (Gap.cs); a short run nothing new.
namespace StrafeFlow;

public sealed partial class StrafeFlow
{
    const float SyncPeak = 0.85f;  // at his own pace a stop needs a run that peaked at this share of Top

    /// <summary>His counter key went down within GapGreenMs of the run key's release, or before it.</summary>
    bool Rolled(float now) => _releaseAt is not { } r || (now - r) * 1000 <= GapGreenMs;

    /// <summary>His run peaked at AtSpeed x Top but not at SyncPeak x Top: a short run at his own pace.</summary>
    bool Near(Session s) => _peak >= AtSpeed * s.Top && _peak < SyncPeak * s.Top;

    /// <summary>His counter tap after a run at SyncPeak: a tap, or late_tap if he had slowed and not rolled.</summary>
    void Roll(Session s, float now, float v)
    {
        if (v >= AtSpeed * s.Top) Tap(now, v);
        else if (Rolled(now)) Tap(now, _peak);  // the stop began at speed: in sync (Sync.cs)
        else LateTap(s, now, v);  // Late.cs
    }
}
