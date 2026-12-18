// The drill without the game: session file, spot rotation, HUD text (Side is DrillCore's,
// plugins/DrillCore/Game.cs). No CounterStrikeSharp types here, so this part is plain C#.
using System.Text.Json.Serialization;
using DrillCore;

namespace TradeDrill;

/// <summary>One trade chance of his matches (written by coach.tradedrill): a mate fell near
/// him; where the three of them stood at that moment.</summary>
public sealed class Spot
{
    [JsonPropertyName("label")] public string Label { get; set; } = "";
    [JsonPropertyName("outcome")] public string Outcome { get; set; } = "missed";  // in the match
    [JsonPropertyName("me")] public Side Me { get; set; } = new();
    [JsonPropertyName("mate")] public Side Mate { get; set; } = new();
    [JsonPropertyName("killer")] public Side Killer { get; set; } = new();
    /// <summary>The killer stands still this long after the cue: then he fights (bot_stop 0).</summary>
    /// <summary>The match's kill of the mate was a headshot: so is the killfeed's (TradeDrill.Death.cs).</summary>
    [JsonPropertyName("headshot")] public bool Headshot { get; set; }
    [JsonPropertyName("react_s")] public float ReactS { get; set; } = 0.4f;
}

/// <summary>session.json: the common part (DrillCore.DrillSession) plus the spots and trades needed.</summary>
public sealed class Session : DrillSession
{
    [JsonPropertyName("wins_needed")] public int WinsNeeded { get; set; } = 2;
    [JsonPropertyName("trade_s")] public float TradeS { get; set; } = 5f;
    [JsonPropertyName("spots")] public List<Spot> Spots { get; set; } = new();
}

/// <summary>Trades and tries per spot; which spot comes next; the HUD line. A miss (lost, missed_*)
/// brings its spot again at once, up to Block tries in a row (review 1797606066: in spot order a missed
/// spot came back about 140 s later; the peeks drill's blocks, PeekReplay Model.cs).</summary>
public sealed class Progress
{
    public const int Block = 3;
    readonly int _need;
    public readonly int[] Wins, Tries;
    public int Current { get; private set; }
    /// <summary>The current spot's try in a row (its block).</summary>
    public int Run { get; private set; } = 1;
    bool _again;

    public Progress(int spots, int winsNeeded)
    {
        _need = Math.Max(1, winsNeeded);
        Wins = new int[spots];
        Tries = new int[spots];
    }

    public int Count => Wins.Length;

    /// <summary>Kept across a hot reload (DrillCore Keep.cs); a build before blocks keeps none: run 1.</summary>
    public sealed record Saved(int[] Wins, int[] Tries, int Current, int Run = 1);
    public Saved Save() => new(Wins.ToArray(), Tries.ToArray(), Current, Run);
    public void Load(Saved k)
    {
        if (k.Wins.Length != Count || k.Tries.Length != Count) return;
        k.Wins.CopyTo(Wins, 0);
        k.Tries.CopyTo(Tries, 0);
        Current = Math.Clamp(k.Current, 0, Math.Max(0, Count - 1));
        Run = Math.Clamp(k.Run, 1, Block);
    }
    public bool Cleared(int i) => Wins[i] >= _need;
    public int ClearedCount => Enumerable.Range(0, Count).Count(Cleared);
    public bool Done => Count > 0 && ClearedCount == Count;

    public void Record(bool won)
    {
        Tries[Current]++;
        if (won) Wins[Current]++;
        _again = !won;
    }

    /// <summary>After a miss, the same spot again until its Block-th try in a row (not on a skip, F7). Else round
    /// robin over the spots not cleared yet, after the current one. False when all are cleared.</summary>
    public bool Next(bool skip = false)
    {
        var again = _again && !skip && Run < Block && !Cleared(Current);
        _again = false;
        if (again)
        {
            Run++;
            return true;
        }
        Run = 1;
        for (var k = 1; k <= Count; k++)
        {
            var i = (Current + k) % Count;
            if (!Cleared(i))
            {
                Current = i;
                return true;
            }
        }
        return false;
    }

    public string Line(string label) =>
        $"Spot {Current + 1}/{Count}: {label}  traded {Wins[Current]}/{Tries[Current]}" + (Run > 1 ? $"  again {Run}/{Block}" : "");

    public string Footer(double secondsLeft) =>
        $"need {_need} trades a spot · cleared {ClearedCount}/{Count} · {DrillKit.Clock(secondsLeft)} left";
}
