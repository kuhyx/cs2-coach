// PeekReplay: F6/F7 (Restart) and the session's end row (Finish: "cleared_after" too, Recent.cs), out of
// PeekReplay.cs for its size.
namespace PeekReplay;

public sealed partial class PeekReplay
{
    void Restart(bool skip)
    {
        if (_phase is Phase.Done or Phase.Idle || _progress == null) return;
        RepOver();
        if (skip && !_progress.Next(skip: true)) return;
        _phase = Phase.Pause;
        Later(0.2f);
    }

    void Finish(string why)
    {
        _phase = Phase.Done;
        if (_progress == null) return;
        DoneConsole();  // PeekReplay.Big.cs
        _d.Row(new Dictionary<string, object?> { ["event"] = why, ["cleared"] = _progress.ClearedCount, ["spots"] = _progress.Count,
            ["lap"] = _progress.Lap, ["perfect"] = why == "complete", ["idle"] = _safety.Total, ["sight_avg"] = SightAvg(),  // PeekReplay.Offset.cs
            ["cleared_after"] = _d.Session is { } se ? _progress.ClearedAfter(se.Spots) : null });  // Recent.cs
    }
}
