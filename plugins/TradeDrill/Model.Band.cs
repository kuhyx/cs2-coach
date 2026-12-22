// Spots near to far (coach.tradeband, review 1797606066: his only trade came on the closest killer, the spots
// past 1300 u got 0 hits in 6 reps yet came up as early as the easy ones). The coach orders the spots by band of
// killer distance (< 900, 900-1400, > 1400 u) and gives each its Band. Only the open bands are served: the next
// opens once Unlock spots of the open one (all, if it has fewer) are cleared or at full speed (Stage Top, the
// review's "stage 2"). Open never closes again, kept across a hot reload. Plain C#, as Model.cs.
namespace TradeDrill;

public sealed partial class Progress
{
    public const int Unlock = 2;
    /// <summary>Per spot: its band (0 the nearest). Names: the bands' names, none on an older session.</summary>
    public readonly int[] Band;
    public readonly string[] Names;
    /// <summary>The farthest band served; Opened: the last rep opened it.</summary>
    public int Open { get; private set; }
    public bool Opened { get; private set; }

    /// <summary>Spots of band b cleared, parked (Model.Park.cs: else a parked near spot would hold the far ones shut) or at full speed.</summary>
    int Up(int b) => Enumerable.Range(0, Count).Count(i => Held(i, b) && (Done(i) || Stage[i] >= Top));

    /// <summary>A spot of band b, not skipped (TradeDrill.Skip.cs): a band skipped whole needs none, so the next opens.</summary>
    bool Held(int i, int b) => Band[i] == b && !_gone.Contains(i);

    int Need(int b) => Math.Min(Unlock, Enumerable.Range(0, Count).Count(i => Held(i, b)));

    bool Farther => Band.Any(x => x > Open);

    int NextBand => Band.Where(x => x > Open).Min();

    /// <summary>Opens the next bands while the open one has its Unlock spots up; true if one opened.</summary>
    bool Widen()
    {
        var opened = false;
        while (Farther && Up(Open) >= Need(Open))
        {
            Open = NextBand;
            opened = true;
        }
        return opened;
    }

    void Widened() => Opened = Widen();

    string Name(int b) => b < Names.Length ? Names[b] : $"{b + 1}";

    /// <summary>The footer's band: "band 1/3: < 900 u (1/2 at full speed opens 900-1400 u)".</summary>
    string BandText()
    {
        if (Count == 0 || Names.Length == 0) return "";
        var b = Band[Current];
        var s = $" · band {b + 1}/{Names.Length}: {Name(b)}";
        return Farther ? s + $" ({Up(Open)}/{Need(Open)} at full speed opens {Name(NextBand)})" : s;
    }

    /// <summary>The result flash's line when the rep opened a band.</summary>
    public string OpenedText => Opened ? $"\nFarther spots open: {Name(Open)}" : "";
}
