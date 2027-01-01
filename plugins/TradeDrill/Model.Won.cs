// The win he can reach (review 1798831481: "there just seems no way for me to win even if I clear every lap
// correctly"; NewLap() always gave another). Won, once: every spot (not skipped, not resting: Model.Park.cs) has its full-speed trades, one later
// lap holding at least two thirds of them was cleared (none parked), and the gate is met: GatePct % of the full-speed
// reps traded, FloorPct % on every spot with FloorReps of them (coach.tradefloor, drills/drill/trade.json). The
// laps go on after it. Kept across a hot reload. Plain C#, as Model.cs.
namespace TradeDrill;

public sealed partial class Progress
{
    public const int GatePct = 60, FloorPct = 34, FloorReps = 4;

    public sealed record WonState(int[] Full, int FullLap, bool Won);

    int[]? _full;  // per spot: its full-speed reps this session
    int[] Full => _full ??= new int[Count];
    int _fullLap;  // the full lap that counts (0: none yet)
    public int WonLap => _fullLap;
    public bool Won { get; private set; }
    /// <summary>The lap NewLap() just ended had nothing parked.</summary>
    public bool LapWasCleared { get; private set; }
    /// <summary>Self-test: any later lap that ends counts (it ends before it could clear a whole one).</summary>
    public bool AnyLap { get; set; }

    /// <summary>Self-test: this many opening reps are no full-speed reps for the gate, being misses it forces itself
    /// (TradeDrill.Test.cs), on the spot it starts at full speed (coach.tradefast.seed).</summary>
    public int Forced { get; set; }

    /// <summary>His full-speed trades, % of the full-speed reps.</summary>
    public int Pct => Full.Sum() == 0 ? 0 : (int)Math.Round(100.0 * Wins.Sum() / Full.Sum());

    bool GateMet => Full.Sum() > 0 && Wins.Sum() * 100 >= GatePct * Full.Sum()
        && Enumerable.Range(0, Count).All(i => Full[i] < FloorReps || Wins[i] * 100 >= FloorPct * Full[i]);

    /// <summary>A rep's end (Record, before the stage moves).</summary>
    void FullRep(int i)
    {
        if (Stage[i] == Top && Tries.Sum() > Forced) Full[i]++;
    }

    /// <summary>The current lap as it stands: a later one, cleared, with two thirds of the spots.</summary>
    void NoteLap()
    {
        LapWasCleared = LapCleared == LapCount;
        if (_fullLap == 0 && Lap > 1 && (AnyLap || LapWasCleared && 3 * LapCount >= 2 * Enumerable.Range(0, Count).Count(i => !Out(i)))) _fullLap = Lap;
    }

    /// <summary>True once: on the rep that wins. Before NewLap(), so a last rep on time's up counts too.</summary>
    public bool CheckWon()
    {
        NoteLap();
        if (Won || _fullLap == 0 || !GateMet || Enumerable.Range(0, Count).Any(i => !Out(i) && Wins[i] < _need))
            return false;
        return Won = true;
    }

    /// <summary>A build before this one counted no full-speed reps: every non-trade is taken as one (never too high).</summary>
    void LoadWon(Saved k)
    {
        if (k.Goal is { } g && g.Full.Length == Count)
        {
            g.Full.CopyTo(Full, 0);
            (_fullLap, Won) = (g.FullLap, g.Won);
        }
        else
            for (var i = 0; i < Count; i++) Full[i] = Wins[i] + Math.Max(0, Tries[i] - Traded[i]);
    }

    WonState SaveWon() => new(Full.ToArray(), _fullLap, Won);
}
