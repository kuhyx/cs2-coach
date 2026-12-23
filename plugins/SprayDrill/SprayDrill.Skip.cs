// SprayDrill: !skip (DrillCore Skip.cs) drops the spot he is on for the session (Tally.Remove), no
// spray, and goes on to the next; the session's laps need one spot fewer.
namespace SprayDrill;

public sealed partial class SprayDrill
{
    /// <summary>A hot reload: the spots skipped before it, out again, and off one of them if it stands there.</summary>
    void Regone()
    {
        foreach (var i in _d.Gone) _tally?.Remove(i);
        if (_tally is { } t && t.Gone(t.Current)) t.Skip();
    }

    (int, string, bool)? SkipAt() => _tally == null || _phase is Phase.Done or Phase.Idle ? null : (_tally.Current, Current?.Label ?? "", _phase is Phase.Ready);

    bool DropSpot(int i)
    {
        if (_tally == null || !_tally.Remove(i)) return false;
        Again(skip: true);
        return true;
    }
}
