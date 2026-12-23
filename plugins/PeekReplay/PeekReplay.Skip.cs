// PeekReplay: !skip (DrillCore Skip.cs) drops the spot he is on for the session, no rep, and goes on.
namespace PeekReplay;

public sealed partial class Progress
{
    readonly HashSet<int> _gone = new();

    /// <summary>Skipped: in no lap again this session (Back, Park.cs). False when no other spot is left.</summary>
    public bool Remove(int i)
    {
        if (i < 0 || i >= Count || (!_gone.Contains(i) && _gone.Count + 1 >= Count)) return false;
        _gone.Add(i);
        (In[i], _parked[i]) = (false, 0);
        return true;
    }

    /// <summary>A hot reload: the spots skipped before it, out again, and off one of them if it stands there.</summary>
    public void Regone(IEnumerable<int> gone)
    {
        foreach (var i in gone) Remove(i);
        if (_gone.Contains(Current) && !Next(skip: true)) NewLap();
    }
}

public sealed partial class PeekReplay
{
    (int, string, bool)? SkipAt() => _progress == null || _phase is Phase.Done or Phase.Idle ? null : (_progress.Current, Current?.Label ?? "", RepOn);

    bool RepOn => _phase is Phase.Replay or Phase.Fight;

    bool DropSpot(int i)
    {
        if (_progress == null || !_progress.Remove(i)) return false;
        if (RepOn) _safety.GiveBack();
        RepOver();
        if (!_progress.Next(skip: true))
        {
            if (_progress.Lap == 1 && _d.Session?.MoreMaps == true)
            {
                Finish("complete");  // as after a rep (EndRep): the rest is cleared, the coach starts the next map
                return true;
            }
            _d.Console(_progress.NewLap());
        }
        _phase = Phase.Pause;
        Later(PauseS);
        return true;
    }
}
