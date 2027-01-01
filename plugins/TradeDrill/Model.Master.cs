// A tighter window on a spot he has mastered (review 1797865499: laps 3 to 6 had 2 misses in all, both at Bombsite A,
// and most reps ended far inside the 5 s window, 2.2 s on average: late laps repeated what he had learned). After
// MasterTrades full-speed trades at a spot this session its window is the median of his kill times there plus
// MasterSlackS; a kill past it is slow. A slow kill is still a trade, for the gate (the 5 s window), the ladder, the weak
// spots, the hints and the lap's run (Tally). Only the spot comes again at once, as after a miss, and that once a spot a
// lap (SlowAgain): review 1798831481 had 11 slow kills, 5 within 0.1 s of the window (one by 0.01 s), and each one
// repeated its spot and did not count toward clearing it, so a real trade felt like a failure; a slack of 0.6 s in place
// of 0.4 s leaves 4 of the 11. The median counts the slow kills too, so the window follows him and never locks a spot.
// None on the slow stage. The kill times and repeats are kept across a hot reload. Plain C#, as Model.cs;
// coach.trademaster.
namespace TradeDrill;

public sealed partial class Progress
{
    public const int MasterTrades = 3;
    public const float MasterSlackS = 0.6f;
    /// <summary>Per spot: his full-speed trades' kill times this session (s after the cue).</summary>
    public readonly List<float>[] Kills;
    /// <summary>The last rep was a trade past its spot's window.</summary>
    public bool Slow { get; private set; }
    /// <summary>The last rep brings its spot again (Next).</summary>
    public bool Again => _again;
    /// <summary>Per spot: the last lap in which a slow kill brought it again (0: none).</summary>
    public int[] SlowLap => _slowLap ??= new int[Count];
    int[]? _slowLap;

    /// <summary>The current spot's window: null on the slow stage or before `after` full-speed trades there.</summary>
    public float? MasterS(int after = MasterTrades)
    {
        if (Count == 0 || StageNow < Top || Kills[Current].Count < Math.Max(1, after)) return null;
        var k = Kills[Current].Order().ToArray();
        return MathF.Round((k[(k.Length - 1) / 2] + k[k.Length / 2]) / 2f + MasterSlackS, 2);
    }

    /// <summary>A rep's end (Record, before Tally and the stage's move): slow or not, and its kill time.</summary>
    void Master(int i, bool won, float? killS, float? window)
    {
        Slow = won && killS > window;
        if (won && Stage[i] == Top && killS is { } s) Kills[i].Add(s);
    }

    /// <summary>After Tally and Park: a slow kill's repeat, if the spot had none this lap and has a try left.</summary>
    bool SlowAgain(int i)
    {
        if (!Slow || SlowLap[i] == Lap || Run >= Block || Done(i)) return false;
        SlowLap[i] = Lap;
        return true;
    }

    /// <summary>A build before this one keeps none: the windows start again.</summary>
    void LoadMaster(Saved k)
    {
        if (k.SlowLap?.Length == Count) k.SlowLap.CopyTo(SlowLap, 0);
        if (k.Kills?.Length != Count) return;
        for (var i = 0; i < Count; i++)
        {
            Kills[i].Clear();
            Kills[i].AddRange(k.Kills[i]);
        }
    }
}
