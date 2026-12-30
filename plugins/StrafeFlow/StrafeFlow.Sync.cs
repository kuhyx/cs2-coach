// StrafeFlow: in sync or not (review 1797522918: one clean % mixed out-of-sync stops, release stops
// and real overshoots, so his 0 % said nothing about what to fix; coach.strafeflowsync scores them
// apart). A stop is in sync when he was at speed as it began: his speed at STOP (at his own pace, at
// his tap) at AtSpeed x Top or more. The session is its Stops synced stops, not judged ones, so the
// gate always has them all; the clock still caps it. Each stop row says "in_sync" and "synced" (so far).
namespace StrafeFlow;

public sealed partial class StrafeFlow
{
    /// <summary>The stop row's sync, counted toward the session.</summary>
    void SyncRow(Session s, Dictionary<string, object?> row)
    {
        LeadRow(s, row);  // before this stop counts
        TurnRow(row);     // its side switched? (StrafeFlow.Turn.cs)
        var sync = _cueSpeed >= AtSpeed * s.Top;
        if (sync) _n.Synced++;
        row["in_sync"] = sync;
        row["synced"] = _n.Synced;
        SideRow(row, sync);  // its run side's counts (StrafeFlow.Side.cs)
    }

    /// <summary>The session's synced stops are all in: complete.</summary>
    bool AllIn(Session s) => s.Stops > 0 && _n.Synced >= s.Stops;
}
