// UtilityDrill: !skip (DrillCore Skip.cs) drops the spot he is on for the session: no throw counted, the
// lap's order goes past it (Gap.cs Next) and later laps leave it out (Tally.Skip).
namespace UtilityDrill;

public sealed partial class Tally
{
    readonly HashSet<int> _gone = new();

    public bool Gone(int i) => _gone.Contains(i);

    /// <summary>Spot i never again this session; false when no other is left.</summary>
    public bool Remove(int i)
    {
        if (i < 0 || i >= _spots || (!_gone.Contains(i) && _gone.Count + 1 >= _spots)) return false;
        _gone.Add(i);
        return true;
    }
}

public sealed partial class UtilityDrill
{
    /// <summary>A hot reload: the spots skipped before it, out again, and off one of them if it stands there.</summary>
    void Regone()
    {
        foreach (var i in _d.Gone) _tally?.Remove(i);
        if (_tally is { } t && t.Gone(t.Current)) t.Skip();
    }

    (int, string, bool)? SkipAt() => _tally == null || _phase is Phase.Done or Phase.Idle ? null : (_tally.Current, Current?.Label ?? "", _phase is Phase.Flying or Phase.Counting);

    bool DropSpot(int i)
    {
        if (_tally == null || !_tally.Remove(i)) return false;
        Restart(skip: true);
        return true;
    }
}
