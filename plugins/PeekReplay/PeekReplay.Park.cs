// PeekReplay: the parking of a spot in game (the rules: Park.cs, the later laps' cap; Slump.cs, a spot lost in a
// row). Each rep row logs "parked_reason" ("reps" or "moving": the rep parked its spot for the block; else null) and
// "hud_park" (the sentence a parking rep put on the HUD, else null). HUD budget: no new line; the rep that parks a
// spot flashes one word and one number in place of its result flash: "PARKED 15" (its later-lap reps) or "PARKED 6"
// (its reps in a row without a win). The spot's name, the reason and the lap's title, when that park ended the lap,
// go to his console [1797866339-1].
namespace PeekReplay;

public sealed partial class PeekReplay
{
    (string Say, string Why, int Lap)? _parkNow;  // this rep parked its spot: the sentence, the console's detail

    /// <summary>The rep row's (after Record, before Next): an away rep, not recorded, parks nothing.</summary>
    Dictionary<string, object?> ParkRow(string result, Spot s)
    {
        if (!_d.On("parking"))
        {
            _progress?.Free();  // the ones parked before he switched it off too
            return new() { ["parked_reason"] = null, ["slump_parked"] = false, ["hud_park"] = null };
        }
        var why = NoTry(result) || _progress is not { } p ? null : p.Capped(Moving);
        _parkNow = why == null ? null : ($"PARKED {_progress!.LaterReps}",
            $"{s.Label} parked: {_progress.LaterReps} reps, {_progress.LaterMoving} moving, off for this block", _progress.Lap);
        var slumped = SlumpRow(result, s);  // Slump.cs
        return new() { ["parked_reason"] = why, ["slump_parked"] = slumped, ["hud_park"] = _parkNow?.Say };
    }

    /// <summary>After Next: the parking rep's sentence replaces its result; the detail to his console.</summary>
    void ParkFlash()
    {
        if (_parkNow is not { } k || _progress is not { } p) return;
        _d.Console(k.Why);
        if (p.Lap > k.Lap) _d.Console($"Lap {p.Lap}: {p.LapCount} spots, {p.Need} head-first wins in a row each");
        _d.Flash(k.Say, 2.5f);
        _parkNow = null;
    }
}
