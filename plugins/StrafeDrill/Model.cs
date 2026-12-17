// The strafe drill without the game: session file, spot rotation, HUD text.
using System.Text.Json.Serialization;
using DrillCore;

namespace StrafeDrill;

/// <summary>One duel spot (written by coach.strafedrill).</summary>
public sealed class Spot
{
    [JsonPropertyName("label")] public string Label { get; set; } = "";
    /// <summary>Me: my gun, where I stood at contact, facing him.</summary>
    [JsonPropertyName("me")] public Side Me { get; set; } = new();
    /// <summary>The killer: his gun, where he stood at contact, how he looked.</summary>
    [JsonPropertyName("killer")] public Side Killer { get; set; } = new();
    [JsonPropertyName("dist")] public float Dist { get; set; }
    /// <summary>Speed above which my first shot is a moving shot (units/s, for my gun).</summary>
    [JsonPropertyName("limit")] public float Limit { get; set; } = 78f;
    [JsonPropertyName("react_s")] public float ReactS { get; set; } = 0.3f;
    /// <summary>The killer's path in from the demo: [t, x, y, z, yaw, pitch], t from 0, ending
    /// where he stood at contact. The bot walks it; empty: he stands there at once.</summary>
    [JsonPropertyName("killer_frames")] public List<float[]> KillerFrames { get; set; } = new();

    public float Walk => KillerFrames.Count > 1 ? KillerFrames[^1][0] : 0f;
}

public sealed class Session : DrillSession
{
    [JsonPropertyName("spots")] public List<Spot> Spots { get; set; } = new();
    /// <summary>Rounds over all spots before the session is complete; 0: until the time is up.</summary>
    [JsonPropertyName("laps")] public int Laps { get; set; }
}

/// <summary>Reps and moving first shots; which spot comes next.</summary>
public sealed class Tally
{
    readonly int _spots;
    int _shots, _moving;
    public int Current { get; private set; }
    public int Reps { get; private set; }

    public Tally(int spots) => _spots = Math.Max(1, spots);

    public void Record(bool? moving)
    {
        Reps++;
        if (moving is { } m)
        {
            _shots++;
            if (m) _moving++;
        }
        Current = (Current + 1) % _spots;
    }

    public void Skip() => Current = (Current + 1) % _spots;

    /// <summary>Kept across a hot reload (DrillCore Keep.cs).</summary>
    public sealed record Saved(int Shots, int Moving, int Current, int Reps);
    public Saved Save() => new(_shots, _moving, Current, Reps);
    public void Load(Saved k) => (_shots, _moving, Current, Reps) = (k.Shots, k.Moving, Math.Clamp(k.Current, 0, _spots - 1), k.Reps);

    public bool Done(int laps) => laps > 0 && Reps >= laps * _spots;

    public string Line(Spot s) => $"Spot {Current + 1}/{_spots}: {s.Label}  ({s.Dist:0} units)";

    public string Footer(double secondsLeft) =>
        $"moving first shots {(_shots > 0 ? $"{100 * _moving / _shots}%" : "-")} of {_shots} · {DrillKit.Clock(secondsLeft)} left";
}
