// PeekReplay: the parking of a lost spot in game (the rule: Slump.cs). Each rep row logs "slump_parked" (true: this
// rep parked its spot till the next lap). HUD budget: no new line; the rep that parks a spot flashes "B vs Catwalk
// parked: come back fresh" in place of its result flash (as Park.cs's cap does), and when that park ended the lap,
// the lap's title after it on the same line. The self-test has the park off (NoSlump, NewProgress).
namespace PeekReplay;

public sealed partial class PeekReplay
{
    (string Label, int Lap)? _slumpNow;  // this rep parked its spot till the next lap

    /// <summary>The rep row's "slump_parked" (after Record and ParkRow; an away rep, not recorded, parks nothing).</summary>
    bool SlumpRow(string result, Spot s)
    {
        var parked = result != Afk && _progress is { } p && p.Slumped();
        _slumpNow = parked ? (s.Label, _progress!.Lap) : null;
        return parked;
    }

    /// <summary>After Next: the parking rep's flash replaces its result (and the lap's title, if it ended the lap).</summary>
    void SlumpFlash()
    {
        if (_slumpNow is not { } k || _progress is not { } p) return;
        var lap = p.Lap > k.Lap ? $". Lap {p.Lap}: {p.LapCount} spots, {p.Need} head-first wins in a row each" : "";
        _d.Flash($"{k.Label} parked: come back fresh{lap}", lap == "" ? 2.5f : 4f);
        _slumpNow = null;
    }
}
