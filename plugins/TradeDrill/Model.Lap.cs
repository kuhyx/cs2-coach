// Laps (review 1797609176, the peeks drill's laps of idea 1797519465-4 ported, PeekReplay Model.cs): all 10 spots
// were cleared 5.8 min into a 20 min block, Under A on 2 trades after 8 losses. The session never ends "complete"
// now, only "timeup". Once every spot of a lap is cleared, the next lap holds the spots traded under LapPct % of
// their reps this session (all of them if none is), near to far as the coach ordered them (coach.tradeband), and
// each needs LapWins full-speed trades in a row: a non-trade starts its run again. Plain C#, as Model.cs.
namespace TradeDrill;

public sealed partial class Progress
{
    readonly int _lapNeed, _lapPct;
    /// <summary>Per spot: its trades this session (any stage), its full-speed trades in a row this lap, in this lap.</summary>
    public readonly int[] Traded, Streak;
    public readonly bool[] In;
    public int Lap { get; private set; } = 1;

    /// <summary>Cleared in this lap: lap 1 its N full-speed trades, later LapWins in a row (a spot not in the lap is done).</summary>
    public bool Cleared(int i) => Lap == 1 ? Wins[i] >= _need : !In[i] || Streak[i] >= _lapNeed;

    /// <summary>The spots cleared in lap 1 (all of them once lap 2 came).</summary>
    public int ClearedCount => Wins.Count(w => w >= _need);
    public int LapCount => In.Count(x => x);
    public int LapCleared => Enumerable.Range(0, Count).Count(i => In[i] && Cleared(i));

    /// <summary>A rep's trade or not, for the lap's run (before Record moves the stage).</summary>
    void Tally(int i, bool won)
    {
        if (won) Traded[i]++;
        if (won && Stage[i] == Top) Streak[i]++;
        else if (!won) Streak[i] = 0;
    }

    /// <summary>Every spot of this lap cleared or parked: the next lap, of the spots parked or traded under LapPct % this
    /// session (none: all), a parked one first, else the nearest. Returns the title flash that tells it.</summary>
    public string NewLap()
    {
        var weak = Enumerable.Range(0, Count).Where(i => Parked[i] || Traded[i] * 100 < _lapPct * Tries[i]).ToArray();
        var next = weak.Length > 0 ? weak : Enumerable.Range(0, Count).ToArray();
        Lap++;
        for (var i = 0; i < Count; i++) (In[i], Streak[i]) = (next.Contains(i), 0);
        (Current, Run, _again) = (Unpark(next), 1, false);
        return $"LAP {Lap}: " + (weak.Length > 0 ? $"your {weak.Length} weak spots" : "every spot again")
            + (weak.Length > 0 ? $"\n(under {_lapPct}% traded)" : "") + $"\n{_lapNeed} trades in a row clear one";
    }

    void LoadLap(Saved k)
    {
        (k.Traded?.Length == Count ? k.Traded : k.Wins).CopyTo(Traded, 0);  // a build before laps: its full-speed trades
        if (k.Streak?.Length != Count || k.In?.Length != Count) return;  // and lap 1
        Lap = Math.Max(1, k.Lap);
        k.Streak.CopyTo(Streak, 0);
        k.In.CopyTo(In, 0);
    }

    string LapLine(string label) => $"Lap {Lap}, spot {Current + 1}/{Count}: {label}  in a row {Streak[Current]}/{_lapNeed}";

    string LapFooter => $"lap {Lap}: {_lapNeed} trades in a row a spot · cleared {LapCleared}/{LapCount}";
}
