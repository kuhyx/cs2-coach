// The rep's start flash (kuhy, 2026-12-20: one big sentence at a time, UtilityDrill.Big.cs): it says what is new at
// this throw ("FIRST THROW COUNTS", "REPEAT: blue ring, blue dot, same jump": Repeat.cs); that bots react goes to his
// console. The try, lap, streak, match numbers and session totals are in the rows, not on the screen.
using DrillCore;

namespace UtilityDrill;

public sealed partial class UtilityDrill
{
    /// <summary>The rep's start flash: what is new at this throw.</summary>
    string Cue(Tally t) => (_repeat is { } b ? b.Cue : t.Counts ? "FIRST THROW COUNTS" : t.Try > 0 ? "AGAIN: green = your match"
           : t.Again ? "ONCE MORE: behind your match" : $"LAP {t.Lap}")
        + (_react && t.Try == 0 ? "\nbots react: they turn from a flash they see" : "");   // the second line: his console
}
