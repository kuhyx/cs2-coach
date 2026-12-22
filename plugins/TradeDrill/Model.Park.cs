// Parked spots (review 1797609737: spot 2, Bombsite A, took 20 of 68 reps, 29 %, and kept coming back through the
// 3-try repeat, while the 7 spots he already traded well got 26 between them). A spot that is not cleared after its
// Park-th rep of the current lap (Session.ParkReps, 8; coach.tradepark) is parked at the end of that rep: Next skips
// it for the rest of the lap, its block's repeat too, and the next lap opens with it (NewLap, Model.Lap.cs). A parked
// spot counts as up for the bands (Model.Band.cs), or a parked near spot would hold the farther ones shut. The rep
// that parks it flashes "parked: Bombsite A (6/20), back in lap 2" (traded of its reps this session); the spot's next
// row, its first back, logs "parked": true. Kept across a hot reload. Plain C#, as Model.cs.
namespace TradeDrill;

public sealed partial class Progress
{
    readonly int _park;
    /// <summary>Per spot: its reps this lap, parked in this lap, parked and not played since (its next row says so).</summary>
    public readonly int[] LapReps;
    public readonly bool[] Parked, Back;
    /// <summary>The last rep parked its spot; the last rep was its spot's first back after it was parked.</summary>
    public bool Parking { get; private set; }
    public bool Returned { get; private set; }

    /// <summary>Nothing more of this spot in this lap: cleared, parked or skipped (TradeDrill.Skip.cs).</summary>
    bool Done(int i) => Cleared(i) || Parked[i] || _gone.Contains(i);

    /// <summary>A rep's end (Record, after Tally): one more rep of the lap; not cleared at the cap, it is parked.</summary>
    void Park(int i)
    {
        LapReps[i]++;
        (Returned, Back[i]) = (Back[i], false);
        Parking = LapReps[i] >= _park && !Cleared(i);
        Parked[i] |= Parking;
    }

    /// <summary>A new lap: the parked spots come back (Back), every count starts again. Returns the spot it opens
    /// with: the first parked one, else the first of the lap.</summary>
    int Unpark(int[] next)
    {
        var first = Array.IndexOf(Parked, true);
        for (var i = 0; i < Count; i++) (Back[i], Parked[i], LapReps[i]) = (Parked[i], false, 0);
        return first >= 0 ? first : next[0];
    }

    /// <summary>The result flash's line when the rep parked its spot.</summary>
    public string ParkText(string label) =>
        Parking ? $"\nparked: {label} ({Traded[Current]}/{Tries[Current]}), back in lap {Lap + 1}" : "";

    /// <summary>A build before parking keeps none: every spot's lap count starts at the reload.</summary>
    void LoadPark(Saved k)
    {
        if (k.LapReps?.Length == Count) k.LapReps.CopyTo(LapReps, 0);
        if (k.Parked?.Length == Count) k.Parked.CopyTo(Parked, 0);
        if (k.Back?.Length == Count) k.Back.CopyTo(Back, 0);
    }
}
