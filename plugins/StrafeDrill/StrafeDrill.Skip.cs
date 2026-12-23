// StrafeDrill: !skip (DrillCore Skip.cs) drops the spot he is on for the session (Tally.Remove, as a
// seed with no place is dropped), no rep, and goes on to the next.
namespace StrafeDrill;

public sealed partial class StrafeDrill
{
    /// <summary>A hot reload: the spots skipped before it, out again, and off one of them if it stands there.</summary>
    void Regone()
    {
        foreach (var i in _d.Gone) _tally?.Remove(i);
        if (_tally is { } t && t.Gone(t.Current)) t.Skip();
    }

    (int, string, bool)? SkipAt() => _tally == null || _phase is Phase.Done or Phase.Idle ? null : (_tally.Current, Current?.Label ?? "", _phase is Phase.Live or Phase.Fight);

    bool DropSpot(int i)
    {
        if (_tally == null || !_tally.Remove(i)) return false;
        if (_wBlock && _d.Session is { } s && !FarLeft(s)) (_wBlock, _tally.Only) = (false, null);  // its last far spot: A-D again
        Restart(skip: true);
        return true;
    }
}
