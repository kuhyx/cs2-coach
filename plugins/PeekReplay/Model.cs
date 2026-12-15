// The drill without the game: session file, the killer's path, spot rotation, HUD text.
// No CounterStrikeSharp types here, so this part is plain C#.
using System.Text.Json;
using System.Text.Json.Serialization;

namespace PeekReplay;

/// <summary>One player's start: gun (weapon_ classname), health, armor, helmet; for me also where and how I looked.</summary>
public sealed class Side
{
    [JsonPropertyName("weapon")] public string Weapon { get; set; } = "weapon_ak47";
    [JsonPropertyName("health")] public int Health { get; set; } = 100;
    [JsonPropertyName("armor")] public int Armor { get; set; }
    [JsonPropertyName("helmet")] public bool Helmet { get; set; }
    [JsonPropertyName("pos")] public float[]? Pos { get; set; }      // x, y, z
    [JsonPropertyName("ang")] public float[]? Ang { get; set; }      // pitch, yaw
}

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

public sealed class Session
{
    [JsonPropertyName("id")] public string Id { get; set; } = "";
    [JsonPropertyName("map")] public string Map { get; set; } = "";
    [JsonPropertyName("wins_needed")] public int WinsNeeded { get; set; } = 2;
    [JsonPropertyName("minutes")] public float Minutes { get; set; } = 10;
    [JsonPropertyName("spots")] public List<Spot> Spots { get; set; } = new();
    /// <summary>Headless self-test (tools/peekserver/e2e.py): a CT bot plays me.</summary>
    [JsonPropertyName("test")] public bool Test { get; set; }

    public static Session? Load(string path)
    {
        try
        {
            return JsonSerializer.Deserialize<Session>(File.ReadAllText(path));
        }
        catch (Exception e) when (e is IOException or JsonException or UnauthorizedAccessException)
        {
            return null;
        }
    }
}

/// <summary>Position, view and velocity of the killer at trace time t (frames interpolated to the tick).</summary>
public readonly record struct Pose(float X, float Y, float Z, float Yaw, float Pitch, float Vx, float Vy, float Vz);

public static class Path16
{
    public static Pose At(List<float[]> f, float t)
    {
        if (f.Count == 0) return default;
        if (t <= f[0][0]) return Make(f[0], f[0], 0f);
        for (var i = 0; i < f.Count - 1; i++)
        {
            if (t <= f[i + 1][0])
            {
                var span = f[i + 1][0] - f[i][0];
                return Make(f[i], f[i + 1], span > 0 ? (t - f[i][0]) / span : 1f);
            }
        }
        var n = f.Count;
        return Make(n > 1 ? f[n - 2] : f[n - 1], f[n - 1], 1f);
    }

    static Pose Make(float[] a, float[] b, float u)
    {
        var dt = b[0] - a[0];
        float L(int k) => a[k] + (b[k] - a[k]) * u;
        float V(int k) => dt > 0 ? (b[k] - a[k]) / dt : 0f;
        return new Pose(L(1), L(2), L(3), Angle(a[4], b[4], u), L(5), V(1), V(2), V(3));
    }

    /// <summary>Yaw the short way round (179 to -179 is 2 degrees, not 358).</summary>
    public static float Angle(float a, float b, float u)
    {
        var d = ((b - a) % 360f + 540f) % 360f - 180f;
        return a + d * u;
    }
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
        $"need {_need} wins a spot · cleared {ClearedCount}/{Count} · {Clock(secondsLeft)} left";

    public static string Clock(double s)
    {
        var t = TimeSpan.FromSeconds(Math.Max(0, s));
        return $"{(int)t.TotalMinutes}:{t.Seconds:00}";
    }
}
