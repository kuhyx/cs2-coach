// The drill without the game: session file, spot rotation, HUD text (Side, Pose and
// Path16 are DrillCore's, plugins/DrillCore/Game.cs).
// No CounterStrikeSharp types here, so this part is plain C#.
using System.Text.Json.Serialization;
using DrillCore;

namespace PeekReplay;

/// <summary>One lost duel to replay (written by coach.peekreplay).</summary>
public sealed class Spot
{
    [JsonPropertyName("label")] public string Label { get; set; } = "";
    [JsonPropertyName("count")] public int Count { get; set; } = 1;
    [JsonPropertyName("me")] public Side Me { get; set; } = new();
    [JsonPropertyName("killer")] public Side Killer { get; set; } = new();
    /// <summary>The killer's path: [t, x, y, z, yaw, pitch], t in s before my death (&lt;= 0), 16 a second.</summary>
    [JsonPropertyName("frames")] public List<float[]> Frames { get; set; } = new();
    /// <summary>My path, same layout: only the self-test uses it (the bot playing me walks it).</summary>
    [JsonPropertyName("me_frames")] public List<float[]> MeFrames { get; set; } = new();
    /// <summary>Trace time at which the bot stops replaying and fights (just before his first recorded shot).</summary>
    [JsonPropertyName("engage_t")] public float EngageT { get; set; }
    /// <summary>His reaction once he sees me or hears me shoot (from the recording).</summary>
    [JsonPropertyName("react_s")] public float ReactS { get; set; } = 0.3f;

    public float Start => Frames.Count > 0 ? Frames[0][0] : 0f;
    public float End => Frames.Count > 0 ? Frames[^1][0] : 0f;
}

/// <summary>session.json: the common part (DrillCore.DrillSession) plus the spots and wins needed.</summary>
public sealed class Session : DrillSession
{
    [JsonPropertyName("wins_needed")] public int WinsNeeded { get; set; } = 2;
    [JsonPropertyName("spots")] public List<Spot> Spots { get; set; } = new();
}

/// <summary>Wins and tries per spot; which spot comes next; the HUD line.</summary>
public sealed class Progress
{
    readonly int _need;
    public readonly int[] Wins, Tries;
    public int Current { get; private set; }

    public Progress(int spots, int winsNeeded)
    {
        _need = Math.Max(1, winsNeeded);
        Wins = new int[spots];
        Tries = new int[spots];
    }

    public int Count => Wins.Length;

    /// <summary>Kept across a hot reload (DrillCore Keep.cs).</summary>
    public sealed record Saved(int[] Wins, int[] Tries, int Current);
    public Saved Save() => new(Wins.ToArray(), Tries.ToArray(), Current);
    public void Load(Saved k)
    {
        if (k.Wins.Length != Count || k.Tries.Length != Count) return;
        k.Wins.CopyTo(Wins, 0);
        k.Tries.CopyTo(Tries, 0);
        Current = Math.Clamp(k.Current, 0, Math.Max(0, Count - 1));
    }
    public bool Cleared(int i) => Wins[i] >= _need;
    public int ClearedCount => Enumerable.Range(0, Count).Count(Cleared);
    public bool Done => Count > 0 && ClearedCount == Count;

    public void Record(bool won)
    {
        Tries[Current]++;
        if (won) Wins[Current]++;
    }

    /// <summary>Round robin over the spots not cleared yet, after the current one. False when all are cleared.</summary>
    public bool Next()
    {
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
        $"Spot {Current + 1}/{Count}: {label}  won {Wins[Current]}/{Tries[Current]}";

    public string Footer(double secondsLeft) =>
        $"need {_need} wins a spot · cleared {ClearedCount}/{Count} · {DrillKit.Clock(secondsLeft)} left";
}
