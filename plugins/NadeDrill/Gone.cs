// NadeDrill: !skip (DrillCore Skip.cs) drops the lineup he is on for the session: no throw counted, its
// retest or comeback unqueued; the rotation goes past it (Tally.Skip).
namespace NadeDrill;

public sealed partial class Tally
{
    readonly HashSet<int> _gone = new();

    public int GoneCount => _gone.Count;
    public bool Gone(int i) => _gone.Contains(i);

    /// <summary>A blind lap's lineups without the gone ones; none left: every other lineup.</summary>
    public List<int> Left(IEnumerable<int> lap) =>
        lap.Where(i => !_gone.Contains(i)).ToList() is { Count: > 0 } l ? l : Enumerable.Range(0, _spots).Where(i => !_gone.Contains(i)).ToList();

    /// <summary>Lineup i never again this session; false when no other is left.</summary>
    public bool Remove(int i)
    {
        if (i < 0 || i >= _spots || (!_gone.Contains(i) && _gone.Count + 1 >= _spots)) return false;
        _gone.Add(i);
        _due.RemoveAll(d => d.Spot == i);
        MixGone(i);   // WrongAim.cs
        return true;
    }
}

public sealed partial class NadeDrill
{
    /// <summary>A hot reload: the lineups skipped before it, out again, and off one of them if it stands there.</summary>
    void Regone()
    {
        foreach (var i in _d.Gone) _tally?.Remove(i);
        if (_tally is { } t && t.Gone(t.Current)) t.Skip();
    }

    (int, string, bool)? SkipAt() => _tally == null || _phase is Phase.Done or Phase.Idle ? null : (_tally.Current, Current?.Label ?? "", _phase is Phase.Flying);

    bool DropSpot(int i)
    {
        if (_tally == null || !_tally.Remove(i)) return false;
        Restart(skip: true);
        return true;
    }
}
