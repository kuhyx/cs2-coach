// PeekReplay: the parking of a lost spot in game (the rule: Slump.cs; its flash: PeekReplay.Park.cs). Each rep row
// logs "slump_parked" (true: this rep parked its spot till the next lap). The self-test has the park off (NoSlump,
// NewProgress).
namespace PeekReplay;

public sealed partial class PeekReplay
{
    /// <summary>The rep row's "slump_parked" (after Record and Capped; an away rep, not recorded, parks nothing).</summary>
    bool SlumpRow(string result, Spot s)
    {
        var parked = result != Afk && _progress is { } p && p.Slumped();
        if (parked) _parkNow = ($"PARKED {_progress!.LostRun}",
            $"{s.Label} parked: {_progress.LostRun} reps in a row without a win, come back fresh", _progress.Lap);
        return parked;
    }
}
