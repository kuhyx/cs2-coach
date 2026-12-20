// What the player sees during a session (DrillCore draws it, with the flash line above).
namespace PeekReplay;

public sealed partial class PeekReplay
{
    string HudBody()
    {
        if (_progress == null || _progress.Count == 0) return "PeekReplay: no lost duels with a replay on this map yet";
        if (_phase == Phase.Done)
            return (_progress.Lap == 1
                ? $"Time's up: {_progress.ClearedCount}/{_progress.Count} spots cleared"
                : $"Time's up in lap {_progress.Lap}: {_progress.LapCleared}/{_progress.LapCount} of its spots cleared") + OffsetHud();  // PeekReplay.Offset.cs
        var line = _progress.Line(Current!.Label) + "\n" + _progress.Footer(_d.SecondsLeft());
        return (_phase == Phase.Wait ? AwayHud() + "\n" + line : line) + IdleHud();  // PeekReplay.Safety.cs
    }
}
