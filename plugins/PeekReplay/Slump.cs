// A spot he keeps losing is parked until the next lap (idea 1797685314-1; review 1797685314: Upper Tunnel vs Upper
// Tunnel took 15 reps, about 2 of the 8.1 minutes on the map, with 0 wins, and he got faster and sloppier with each
// try). Ported from the trade drill's lap cap (idea 1797609737-2, plugins/TradeDrill/Model.Park.cs) and built on
// the block repeat (idea 1797596495-2): a spot with SlumpReps (6) reps in a row in this lap without a win ('W' of
// the stage ladder, Stage.cs: head first or one shot, not moving, no hint) is parked till the next lap, in any lap:
// Next skips it, its block repeat too, and the next lap opens with it among the misses. It works beside the
// ladder, which at the same 6th rep moves a Top spot down a stage (a lap's counts, not the ladder's, start again
// with the lap), and beside Park.cs's cap for the block, which wins when both fire on one rep. Reps away (not
// recorded) count nothing. The self-test sets NoSlump: its staged cases lose 6 reps in a row on a spot before the laps it checks are played.
// A hot reload starts the counts again (a parked
// spot stays parked: Park.cs saves it). Plain C#, as Model.cs.
namespace PeekReplay;

public sealed partial class Progress
{
    public const int SlumpReps = 6, NoSlump = 1000;
    /// <summary>Reps in a row without a win in a lap before a spot is parked (the self-test sets NoSlump).</summary>
    public int Slump { get; set; } = SlumpReps;
    int[] _lostRun = Array.Empty<int>(), _lostLap = Array.Empty<int>();  // per spot: reps without a win in a row, and its lap

    /// <summary>The current spot's reps in a row without a win (after Slumped).</summary>
    public int LostRun => _lostRun[Current];

    /// <summary>A rep recorded at the current spot (after Record and Capped): true if it parked the spot till the next lap.</summary>
    public bool Slumped()
    {
        if (_lostRun.Length != Count) (_lostRun, _lostLap) = (new int[Count], new int[Count]);
        var i = Current;
        _lostRun[i] = _lostLap[i] == Lap && !StageWin ? _lostRun[i] + 1 : StageWin ? 0 : 1;
        _lostLap[i] = Lap;
        if (_lostRun[i] < Slump || Parked(i) || Cleared(i)) return false;
        (_parked[i], Miss[i], _lostRun[i]) = (Lap + 1, true, 0);
        return true;
    }
}
