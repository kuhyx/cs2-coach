// What the player sees during a session: one big sentence under the crosshair (DrillCore BigHud + OneSentence,
// PeekReplay.Big.cs), a flash's first line in its place while one is up.
namespace PeekReplay;

public sealed partial class PeekReplay
{
    string HudBody()
    {
        if (_progress == null || _progress.Count == 0) return "PeekReplay: no lost duels with a replay on this map yet";
        if (_phase == Phase.Done)
            return _progress.Lap == 1
                ? $"Time's up: {_progress.ClearedCount}/{_progress.Count} spots cleared"
                : $"Time's up in lap {_progress.Lap}: {_progress.LapCleared}/{_progress.LapCount} of its spots cleared";  // the crosshair lines: DoneConsole
        return BigLine();  // PeekReplay.Big.cs
    }
}
