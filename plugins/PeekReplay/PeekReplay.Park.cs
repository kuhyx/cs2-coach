// PeekReplay: the later laps' cap in game (the rule: Park.cs). Each rep row logs "parked_reason" ("reps" or
// "moving": the rep parked its spot for the block; else null). HUD budget: no new line; the rep that parks a spot
// flashes "B vs Catwalk parked: 15 reps, 4 moving. Off for this block" in place of its result flash (as "Spot
// cleared" does), and when that park ended the lap, the lap's title card after it on the same line.
namespace PeekReplay;

public sealed partial class PeekReplay
{
    (string Label, int Reps, int Moving, int Lap)? _parkedNow;  // this rep parked its spot

    /// <summary>The rep row's (after Record, before Next): an away rep, not recorded, parks nothing.</summary>
    Dictionary<string, object?> ParkRow(string result, Spot s)
    {
        var why = result == Afk || _progress is not { } p ? null : p.Capped(Moving);
        _parkedNow = why == null ? null : (s.Label, _progress!.LaterReps, _progress.LaterMoving, _progress.Lap);
        return new() { ["parked_reason"] = why, ["slump_parked"] = SlumpRow(result, s) };  // Slump.cs
    }

    /// <summary>After Next: the parking rep's flash replaces its result (and the lap's title, if it ended the lap).</summary>
    void ParkFlash()
    {
        SlumpFlash();  // Slump.cs
        if (_parkedNow is not { } k || _progress is not { } p) return;
        var lap = p.Lap > k.Lap ? $". Lap {p.Lap}: {p.LapCount} spots, {p.Need} head-first wins in a row each" : "";
        _d.Flash($"{k.Label} parked: {k.Reps} reps, {k.Moving} moving. Off for this block{lap}", lap == "" ? 2.5f : 4f);
        _parkedNow = null;
    }
}
