// Parked spots (review 1797609737: spot 2, Bombsite A, took 20 of 68 reps, 29 %, and kept coming back through the
// 3-try repeat, while the 7 spots he already traded well got 26 between them). A spot that is not cleared after its
// Park-th rep of the current lap (Session.ParkReps, 8; coach.tradepark) is parked at the end of that rep: Next skips
// it for the rest of the lap, its block's repeat too, and the next lap opens with it (NewLap, Model.Lap.cs). A parked
// spot counts as up for the bands (Model.Band.cs), or a parked near spot would hold the farther ones shut. The rep
// that parks it flashes "parked: Bombsite A (6/20), back in lap 2" (traded of its reps this session); the spot's next
// row, its first back, logs "parked": true. Kept across a hot reload. Plain C#, as Model.cs.
// A parked spot never fills a lap alone (review 1798831481: lap 5 was Bombsite A by itself, 19 of the 54 reps from
// lap 3 on): a lap holds at least MinLap spots (Fill), a spot once parked is not served twice in a row outside its
// miss repeats (a cleared one of the lap comes in between, "filler": true, no rep of the lap's cap), and parked in
// RestParks laps it rests for the session; coach.tradepark puts it first in the next one.
namespace TradeDrill;

public sealed partial class Progress
{
    public const int MinLap = 4, RestParks = 2;
    readonly int _park;
    /// <summary>Per spot: its reps this lap, parked in this lap, parked and not played since (its next row says so).</summary>
    public readonly int[] LapReps;
    public readonly bool[] Parked, Back;
    /// <summary>Spot -> the laps it was parked in; the spots resting (parked in RestParks of them).</summary>
    readonly Dictionary<int, int> _parks = new();
    readonly HashSet<int> _resting = new();
    /// <summary>The last rep parked its spot; the last rep was its spot's first back after it was parked.</summary>
    public bool Parking { get; private set; }
    public bool Returned { get; private set; }
    /// <summary>The last rep's park rested its spot.</summary>
    public bool Rested { get; private set; }
    /// <summary>The current rep is at a cleared spot, only so that a parked one does not come twice in a row.</summary>
    public bool Filler { get; private set; }

    /// <summary>Skipped (TradeDrill.Skip.cs) or resting: in no lap any more.</summary>
    bool Out(int i) => _gone.Contains(i) || _resting.Contains(i);

    /// <summary>Nothing more of this spot in this lap: cleared, parked, resting or skipped.</summary>
    bool Done(int i) => Cleared(i) || Parked[i] || Out(i);

    /// <summary>A rep's end (Record, after Tally): one more rep of the lap; not cleared at the cap, it is parked, and
    /// rests if that was its RestParks-th lap, unless under 2 other spots would be left.</summary>
    void Park(int i)
    {
        if (!Filler) LapReps[i]++;
        (Returned, Back[i]) = (Back[i], false);
        Parking = !Filler && LapReps[i] >= _park && !Cleared(i);
        if (Parking) _parks[i] = _parks.GetValueOrDefault(i) + 1;
        Rested = Parking && _parks[i] >= RestParks && Enumerable.Range(0, Count).Count(j => j != i && !Out(j)) >= 2;
        if (Rested) _resting.Add(i);
        else Parked[i] |= Parking;
    }

    /// <summary>Traded of its reps this session, 0 with none.</summary>
    float Rate(int i) => Tries[i] == 0 ? 0f : (float)Traded[i] / Tries[i];

    /// <summary>The spots a lap can still hold; skips that leave under 2 wake the resting ones.</summary>
    int[] Left()
    {
        if (Enumerable.Range(0, Count).Count(i => !Out(i)) < 2) _resting.Clear();
        return Enumerable.Range(0, Count).Where(i => !Out(i)).ToArray();
    }

    /// <summary>`next`, filled to MinLap from `left` with the spots of the lowest trade % (a tie: the nearer).</summary>
    int[] Fill(int[] next, int[] left) => next.Concat(left.Except(next).Where(i => Band[i] <= Open).OrderBy(Rate)
        .ThenBy(i => i).Take(Math.Max(0, MinLap - next.Length))).Order().ToArray();

    /// <summary>The spot to play between two reps of the parked spot p: the lap's other one of the lowest trade %.</summary>
    int? Between(int p) => Enumerable.Range(0, Count).Where(i => i != p && In[i] && !Parked[i] && !Out(i) && Band[i] <= Open)
        .OrderBy(Rate).ThenBy(i => i).Select(i => (int?)i).FirstOrDefault();

    /// <summary>A new lap: the parked spots come back (Back), every count starts again. Returns the spot it opens
    /// with: the first parked one, else the first of the lap. A once-parked one just played waits one rep: another
    /// parked one opens, else the lap's spot before it, so that it comes second.</summary>
    int Unpark(int[] next)
    {
        var first = Array.IndexOf(Parked, true);
        var open = first >= 0 ? first : next[0];
        if (open == Current && _parks.ContainsKey(open) && next.Length > 1)
        {
            var other = Enumerable.Range(0, Count).Where(i => Parked[i] && i != open).Select(i => (int?)i).FirstOrDefault();
            open = other ?? next[(Array.IndexOf(next, open) + next.Length - 1) % next.Length];
        }
        for (var i = 0; i < Count; i++) (Back[i], Parked[i], LapReps[i]) = (Parked[i], false, 0);
        Filler = false;
        return open;
    }

    /// <summary>The result flash's line when the rep parked its spot.</summary>
    public string ParkText(string label) => !Parking ? "" :
        $"\n{(Rested ? "rests" : "parked")}: {label} ({Traded[Current]}/{Tries[Current]}), "
        + (Rested ? "first next session" : $"back in lap {Lap + 1}");

    /// <summary>A build before parking keeps none: every spot's lap count starts at the reload.</summary>
    void LoadPark(Saved k)
    {
        if (k.LapReps?.Length == Count) k.LapReps.CopyTo(LapReps, 0);
        if (k.Parked?.Length == Count) k.Parked.CopyTo(Parked, 0);
        if (k.Back?.Length == Count) k.Back.CopyTo(Back, 0);
        foreach (var p in k.Parks ?? Array.Empty<int[]>()) _parks[p[0]] = p[1];
        _resting.UnionWith(k.Resting ?? Array.Empty<int>());
        Filler = k.Filler;
    }
}
