// TradeDrill: !skip (DrillCore Skip.cs) drops the spot he is on for the session, no rep, and goes on.
using CounterStrikeSharp.API;

namespace TradeDrill;

public sealed partial class Progress
{
    readonly HashSet<int> _gone = new();

    /// <summary>Skipped: never again this session (done in every lap). False when no other spot is left.</summary>
    public bool Remove(int i)
    {
        if (i < 0 || i >= Count || (!_gone.Contains(i) && _gone.Count + 1 >= Count)) return false;
        _gone.Add(i);
        (In[i], Parked[i], Back[i]) = (false, false, false);  // Unpark opens a lap with the first parked one
        Widen();  // Model.Band.cs
        return true;
    }

    /// <summary>A hot reload: the spots skipped before it, out again, and off one of them if it stands there.</summary>
    public void Regone(IEnumerable<int> gone)
    {
        foreach (var i in gone) Remove(i);
        if (_gone.Contains(Current) && !Next(skip: true)) NewLap();
    }
}

public sealed partial class TradeDrill
{
    (int, string, bool)? SkipAt() => _progress == null || _phase is Phase.Done or Phase.Idle ? null : (_progress.Current, Current?.Label ?? "", _phase is Phase.Live);

    bool DropSpot(int i)
    {
        if (_progress == null || !_progress.Remove(i)) return false;
        Server.ExecuteCommand("bot_stop 1");
        HideHint();
        if (!_progress.Next(skip: true)) _d.Console(_progress.NewLap());
        _phase = Phase.Pause;
        Later(PauseS);
        return true;
    }
}
