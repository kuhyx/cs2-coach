// The xhair drill without the game: session file, spot rotation, the angle measure, HUD text.
using System.Text.Json.Serialization;
using DrillCore;

namespace XhairReplay;

/// <summary>One lost duel as a crosshair spot (written by coach.xhairreplay).</summary>
public sealed class Spot
{
    [JsonPropertyName("label")] public string Label { get; set; } = "";
    /// <summary>Me: my gun, health, armor; where I stood LEAD_S before contact and how I looked.</summary>
    [JsonPropertyName("me")] public Side Me { get; set; } = new();
    /// <summary>The killer: his gun, health, armor; where he stood at contact and how he looked.</summary>
    [JsonPropertyName("killer")] public Side Killer { get; set; } = new();
    /// <summary>My path from the start to contact: [t, x, y, z, yaw, pitch], t from 0. The self-test bot walks it.</summary>
    [JsonPropertyName("me_frames")] public List<float[]> MeFrames { get; set; } = new();
    /// <summary>His reaction once he sees me or hears me shoot (from the recording).</summary>
    [JsonPropertyName("react_s")] public float ReactS { get; set; } = 0.3f;
    /// <summary>Degrees my crosshair was off his head at contact in the match: the number to beat.</summary>
    [JsonPropertyName("match_deg")] public float MatchDeg { get; set; }

    public float Lead => MeFrames.Count > 0 ? MeFrames[^1][0] : 1.5f;
}

public sealed class Session : DrillSession
{
    [JsonPropertyName("spots")] public List<Spot> Spots { get; set; } = new();
    /// <summary>Reps per run: a run is clean when every rep in it was won with every hit on the head.</summary>
    [JsonPropertyName("run_len")] public int RunLen { get; set; } = 5;
    /// <summary>Rounds over all spots before the session is complete; 0: until the time is up.</summary>
    [JsonPropertyName("laps")] public int Laps { get; set; }
    /// <summary>Crosshair height: units his crosshair may sit above or below the head (at the
    /// bot's distance) when he first sees him; more fails the rep at once. 0: not judged.</summary>
    [JsonPropertyName("height_tol")] public float HeightTol { get; set; } = 12f;
}

public static class Aim
{
    /// <summary>Degrees between a view (pitch, yaw) from `eye` and the point `head`: the yaw and
    /// pitch errors combined, the same measure as coach.xhairreplay.off_deg.</summary>
    public static float OffDeg(float ex, float ey, float ez, float pitch, float yaw, float hx, float hy, float hz)
    {
        double dx = hx - ex, dy = hy - ey, dz = hz - ez;
        var wantYaw = Math.Atan2(dy, dx) * 180 / Math.PI;
        var wantPitch = -Math.Atan2(dz, Math.Sqrt(dx * dx + dy * dy)) * 180 / Math.PI;
        var dYaw = ((yaw - wantYaw) % 360 + 540) % 360 - 180;
        return (float)Math.Round(Math.Sqrt(dYaw * dYaw + (pitch - wantPitch) * (pitch - wantPitch)), 1);
    }

    /// <summary>Crosshair height against the head, in units, at the head's distance along the
    /// ground: where the view's pitch line passes over (hx, hy), minus hz. Positive: too high.
    /// Yaw plays no part, so it holds while he is still turning toward him.</summary>
    public static float HeightOff(float ex, float ey, float ez, float pitch, float hx, float hy, float hz)
    {
        double dx = hx - ex, dy = hy - ey;
        var p = Math.Clamp(pitch, -89f, 89f) * Math.PI / 180;
        return (float)Math.Round(ez - Math.Sqrt(dx * dx + dy * dy) * Math.Tan(p) - hz, 1);
    }

    /// <summary>"12u too low" / "8u too high".</summary>
    public static string Height(float off) => $"{Math.Abs(off):0}u too {(off < 0 ? "low" : "high")}";

    /// <summary>Degrees his view's yaw is off the head's: positive, his crosshair is left of it.</summary>
    public static float SideOff(float ex, float ey, float yaw, float hx, float hy)
    {
        var want = Math.Atan2(hy - ey, hx - ex) * 180 / Math.PI;
        return (float)Math.Round(((yaw - want) % 360 + 540) % 360 - 180, 1);
    }

    /// <summary>Where his crosshair was and what to do about it, in words: height first
    /// (units at his distance), then the side (degrees), then the fix.</summary>
    public static string Advice(float height, float side, float tol, float sideTol = 3f)
    {
        var low = height < -tol;
        var high = height > tol;
        var wide = Math.Abs(side) > sideTol;
        var what = (low || high ? $"crosshair {Height(height)}" : "height OK")
            + (wide ? $", {Math.Abs(side):0}° too far {(side > 0 ? "left" : "right")}" : "");
        var fix = low ? "raise it to head height before he shows"
            : high ? "lower it to head height before he shows"
            : wide ? "aim at the edge he comes out of"
            : "good placement";
        return $"{what}: {fix}";
    }
}

/// <summary>Reps and clean runs over the session; which spot comes next.</summary>
public sealed class Tally
{
    readonly int _spots, _runLen;
    readonly List<bool> _clean = new();
    readonly List<float> _deg = new();
    public int Current { get; private set; }

    public Tally(int spots, int runLen)
    {
        _spots = Math.Max(1, spots);
        _runLen = Math.Max(1, runLen);
    }

    public int Reps => _clean.Count;
    public int CleanRuns => Enumerable.Range(0, Reps / _runLen).Count(r => _clean.Skip(r * _runLen).Take(_runLen).All(c => c));
    public float? Median => _deg.Count == 0 ? null : _deg.OrderBy(d => d).ElementAt(_deg.Count / 2);

    public void Record(bool clean, float? deg)
    {
        _clean.Add(clean);
        if (deg is { } d) _deg.Add(d);
        Current = (Current + 1) % _spots;
    }

    public void Skip() => Current = (Current + 1) % _spots;

    /// <summary>Done after `laps` rounds over the spots (0: never, the time ends it).</summary>
    public bool Done(int laps) => laps > 0 && Reps >= laps * _spots;

    public string Line(Spot s) => $"Spot {Current + 1}/{_spots}: {s.Label}  (in the match: {s.MatchDeg:0}° off)";

    public string Footer(double secondsLeft) =>
        $"median {(Median is { } m ? $"{m:0.0}°" : "-")} · clean runs {CleanRuns} · {DrillKit.Clock(secondsLeft)} left";
}
