// A drill session starts: the Drill's OnSession (its Setup at the map start, and at a hot reload's load).
// After a hot reload the old build's rep can still fire for a moment: its shot reached the new build 18 ms
// after this (trace 21:10:39.178, "a shot went off between reps"). So the guns are held here at once, as a
// rep's end holds them (RepOver), not from the next tick's Unarmed.
using DrillCore;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    /// <summary>The session starts, new or kept by a hot reload: no rep runs yet.</summary>
    void SessionStart()
    {
        _progress = NewProgress();
        if (_progress != null && _d.Kept<Progress.Saved>() is { } k) _progress.Load(k);
        _progress?.Regone(_d.Gone);  // skipped before a reload (PeekReplay.Skip.cs)
        _safety = new Safety();
        _phase = Phase.Idle;
        RepOver();
    }
}
