// The timings drill without the game: session file, route rotation, arrival, HUD text.
using System.Text.Json.Serialization;
using DrillCore;

namespace TimingsDrill;

/// <summary>One route (written by coach.timingsdrill): from a spawn to where he died, as he walked it.</summary>
public sealed class Route
{
    [JsonPropertyName("side")] public string SideName { get; set; } = "";
    [JsonPropertyName("place")] public string Place { get; set; } = "";
    [JsonPropertyName("label")] public string Label { get; set; } = "";
    /// <summary>The spawn pose of the round it came from: pos, ang [pitch, yaw].</summary>
    [JsonPropertyName("start")] public Side Start { get; set; } = new();
    /// <summary>Where he entered the place (player origin).</summary>
    [JsonPropertyName("target")] public float[] Target { get; set; } = new float[3];
    [JsonPropertyName("radius")] public float Radius { get; set; } = 200f;
    [JsonPropertyName("par_s")] public float ParS { get; set; }
    [JsonPropertyName("match_s")] public float? MatchS { get; set; }
    [JsonPropertyName("tol_s")] public float TolS { get; set; } = 1f;
    /// <summary>[t, x, y, z, yaw, pitch] arriving at par_s: the self-test bot is moved along it.</summary>
    [JsonPropertyName("path")] public List<float[]> Path { get; set; } = new();

    /// <summary>No arrival by then: a timeout.</summary>
    public float MaxS => Math.Max(2f * ParS, ParS + 10f);

    public bool Arrived(string? place, float x, float y, float z)
    {
        if (!string.IsNullOrEmpty(place) && place == Place) return true;
        float dx = x - Target[0], dy = y - Target[1], dz = z - Target[2];
        return dx * dx + dy * dy + dz * dz <= Radius * Radius;
    }

    /// <summary>How far (x, y, z) is from the spawn pose; no pose: as if far away.</summary>
    public float FromStart(float x, float y, float z) => Start.Pos is { Length: >= 3 } p
        ? MathF.Sqrt((x - p[0]) * (x - p[0]) + (y - p[1]) * (y - p[1]) + (z - p[2]) * (z - p[2]))
        : float.MaxValue;

    public bool OnPace(float secs) => secs <= ParS + TolS;
}

public sealed class Session : DrillSession
{
    [JsonPropertyName("routes")] public List<Route> Routes { get; set; } = new();
    [JsonPropertyName("laps")] public int Laps { get; set; } = 1;
    /// <summary>Runs of a route before the next one.</summary>
    [JsonPropertyName("per_route")] public int PerRoute { get; set; } = 2;
    [JsonPropertyName("countdown")] public int Countdown { get; set; } = 3;
    /// <summary>Self-test only: the bot stands still once before each of its first N runs.</summary>
    [JsonPropertyName("test_still")] public int TestStill { get; set; }
}

/// <summary>Runs and runs on pace; which route and run come next.</summary>
public sealed class Tally
{
    readonly int _routes, _per;
    int _onPace;
    public int Current { get; private set; }
    public int OnPace => _onPace;
    public int Run { get; private set; }
    public int Runs { get; private set; }
    /// <summary>Routes finished (all runs done or skipped), over all laps.</summary>
    public int Visits { get; private set; }

    public Tally(int routes, int perRoute)
    {
        _routes = Math.Max(1, routes);
        _per = Math.Max(1, perRoute);
    }

    public void Record(bool onPace)
    {
        Runs++;
        if (onPace) _onPace++;
        if (++Run >= _per) Skip();
    }

    readonly HashSet<int> _gone = new();  // !skip (DrillCore Skip.cs)
    public bool Gone(int i) => _gone.Contains(i);

    /// <summary>!skip: spot i never again this session; false when no other is left.</summary>
    public bool Remove(int i)
    {
        if (i < 0 || i >= _routes || (!_gone.Contains(i) && _gone.Count + 1 >= _routes)) return false;
        _gone.Add(i);
        return true;
    }

    public void Skip()
    {
        Run = 0;
        do (Visits, Current) = (Visits + 1, (Current + 1) % _routes); while (_gone.Contains(Current));  // past the skipped ones
    }

    public bool Done(int laps) => laps > 0 && Visits >= laps * _routes;

    /// <summary>Kept across a hot reload (DrillCore Keep.cs).</summary>
    public sealed record Saved(int OnPace, int Current, int Run, int Runs, int Visits);
    public Saved Save() => new(_onPace, Current, Run, Runs, Visits);
    public void Load(Saved k) => (_onPace, Current, Run, Runs, Visits) =
        (k.OnPace, Math.Clamp(k.Current, 0, _routes - 1), Math.Clamp(k.Run, 0, _per - 1), k.Runs, k.Visits);

    public string Line(Route r) =>
        $"Route {Current + 1}/{_routes}: {r.Label}  (run {Run + 1}/{_per})\npar {r.ParS:0.0}s" +
        (r.MatchS is { } m ? $" · your match best {m:0.0}s" : "");

    public string Footer(double secondsLeft) => $"on pace {_onPace}/{Runs} · {DrillKit.Clock(secondsLeft)} left";
}
