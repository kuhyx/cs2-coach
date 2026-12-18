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

    /// <summary>Won or lost, his last reps at this spot before this session (the coach's
    /// history, oldest first): the spot's weight starts from them.</summary>
    [JsonPropertyName("recent")] public List<bool> Recent { get; set; } = new();
    /// <summary>Five wins in a row with the height kept earlier today: not drawn again today.</summary>
    [JsonPropertyName("retired")] public bool Retired { get; set; }

    public float Lead => MeFrames.Count > 0 ? MeFrames[^1][0] : 1.5f;
    /// <summary>In the match he looked elsewhere (more than AngleDeg off): a wrong-angle spot,
    /// not a crosshair-height one. He gets a second before the bot may fight, to turn.</summary>
    public bool Angle => MatchDeg > Aim.AngleDeg;
    /// <summary>Seconds into the rep before height is judged: the start is the match's view, and
    /// a big turn takes time (0.5 s; 1.3 s for a spot 146 degrees off).</summary>
    public float Grace => Math.Max(0.5f, 0.3f + MatchDeg / 150f);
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
    /// <summary>The first spot, 1-based (0: drawn by weight): a session resumed after a crash
    /// starts where the crashed one was.</summary>
    [JsonPropertyName("start_spot")] public int StartSpot { get; set; }
    /// <summary>Active seconds of training by weight before the test laps (TestLap.cs).</summary>
    [JsonPropertyName("test_after_s")] public float TestAfterS { get; set; } = 660f;
    /// <summary>Test laps per session: run_len different spots each, drawn evenly.</summary>
    [JsonPropertyName("test_laps")] public int TestLaps { get; set; } = 3;
}

public static class Aim
{
    /// <summary>A spot more than this off in the match is about the angle, not the height.</summary>
    public const float AngleDeg = 30f;
    /// <summary>Height counts only while his view is this close to the head sideways.</summary>
    public const float SideTol = 15f;
    /// <summary>The height band at range: never tighter than this many degrees (kuhy, 2026-12-18: a flat
    /// 12 units was 0.3 degrees at 2193 units, smaller than the head; 22 of 88 height fails were under 1 degree).</summary>
    public const float TolDeg = 1f;
    /// <summary>A sniper's band reaches this much lower: an AWP or Scout body shot kills (kuhy, 2026-12-18:
    /// "AWP especially seems to never work").</summary>
    public const float SniperLowU = 24f;

    /// <summary>The height band (units below, above the head) at `ground` units: the session's tolerance
    /// or TolDeg there, the wider; a sniper's reaches SniperLowU lower.</summary>
    public static (float Lo, float Hi) Band(float tol, float? ground, string weapon)
    {
        var t = Math.Max(tol, ground is { } g ? g * MathF.Tan(TolDeg * MathF.PI / 180) : tol);
        return (-(t + (weapon is "weapon_awp" or "weapon_ssg08" ? SniperLowU : 0)), t);
    }

    /// <summary>Out of the band (height or side) this long on end, from the grace on, fails the rep: a
    /// view still turning onto him or a twitch is no fail (kuhy, 2026-12-18: "sometimes I fail by just moving").</summary>
    public const float OutS = 0.15f;

    /// <summary>Why a rep failed on height or side, for the HUD: "crosshair 19u LOW (the band: 15u under
    /// to 15u over his head)"; side first, as height counts only facing him.</summary>
    public static string Why(float height, float sideOff, (float Lo, float Hi)? band)
    {
        if (Math.Abs(sideOff) > SideTol)
            return $"crosshair {Math.Abs(sideOff):0}° {(sideOff > 0 ? "LEFT" : "RIGHT")} of him (at most {SideTol:0}°): face him";
        if (band is not { } b) return "";
        var way = height < b.Lo ? $"{-height:0}u LOW" : $"{height:0}u HIGH";
        return $"crosshair {way} for {OutS:0.00}s (the band: {-b.Lo:0}u under to {b.Hi:0}u over his head)";
    }

    /// <summary>A head's radius, world units.</summary>
    public const float HeadR = 4.5f;
    const float Hair = 3f, OnMin = 0.4f, OnMax = 2.5f;

    /// <summary>Degrees his crosshair may be off the head's middle to be on it, at `dist` units:
    /// the head plus a hair, atan((HeadR + 3) / dist), within 0.4..2.5 (idea 1797519772-1; a flat
    /// 2.5 was 40-55 units, several head widths, at Catwalk or CT-spawn range).</summary>
    public static float OnDeg(float dist) => dist <= 0 ? OnMax
        : Math.Clamp(MathF.Atan((HeadR + Hair) / dist) * 180 / MathF.PI, OnMin, OnMax);

    /// <summary>A kill in more shots than this is a spray, no win (idea 1797519772-4).</summary>
    public const int SprayShots = 3;

    /// <summary>A rep's result: a kill ("won") stays won only in SprayShots shots or fewer with
    /// his first hit on the head (`firstHead`), else "won_spray" (spot 1 of review 1797519772 was
    /// "won" in 17, 5 and 16 shots, which lowered its weight and hid the problem).</summary>
    public static string Kill(string result, int shots, bool? firstHead) =>
        result == "won" && (shots > SprayShots || firstHead != true) ? "won_spray" : result;

    /// <summary>Seen this soon into the rep: he is in view at its start, a flick rep.</summary>
    public const float FlickS = 0.1f;

    /// <summary>A flick rep's grace: 0.25 s plus 1 s per 120 degrees his view starts off the head
    /// (idea 1797519772-2: 47 degrees off on Mirage spot 8 had 0.5 s), never less than the spot's.</summary>
    public static float FlickGrace(float spotGrace, float startOff) => Math.Max(spotGrace, 0.25f + startOff / 120f);

    /// <summary>Seen once, his head out of sight this long ends the rep (idea 1797519772-6: Mirage
    /// spot 6 ran 9 time-outs of 7.45 s, mostly shots at a box): with a shot, timed from the later
    /// of the last sight and his first shot; with none, from the last sight.</summary>
    public const float HiddenShotS = 1f, HiddenNoShotS = 2f;

    /// <summary>The time-out once his head has been out of sight `hiddenS` (the dead clock), else
    /// null: "timeout_missed" after a shot, "timeout_noshot" with none.</summary>
    public static string? Dead(int shots, float hiddenS) => shots > 0
        ? (hiddenS >= HiddenShotS ? "timeout_missed" : null)
        : (hiddenS >= HiddenNoShotS ? "timeout_noshot" : null);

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

    /// <summary>Degrees his view's yaw is off the head's: positive, his crosshair is left of it.</summary>
    public static float SideOff(float ex, float ey, float yaw, float hx, float hy)
    {
        var want = Math.Atan2(hy - ey, hx - ex) * 180 / Math.PI;
        return (float)Math.Round(((yaw - want) % 360 + 540) % 360 - 180, 1);
    }
}

/// <summary>Reps over the session; which spot comes next, by weakness, or in a test lap evenly.</summary>
public sealed class Tally
{
    const int Window = 10, RetireWins = 5;
    const float Floor = 0.1f;
    readonly IReadOnlyList<Spot> _s;
    readonly Random _rng;
    readonly List<bool> _clean = new();
    readonly List<float> _deg = new();
    List<List<bool>> _recent;      // per spot: won, the last Window reps (before, then now)
    List<int> _streak;             // per spot: wins in a row with the height kept, this session
    List<List<float>> _height;     // per spot: height_off this session (+ too high)
    public int Current { get; private set; }
    public TestLaps Test { get; }
    /// <summary>Which reps show the head-height line (Hint.cs, idea 1797519772-7).</summary>
    public Hints Hint { get; }

    /// <param name="elapsed">the session's active seconds so far (the test laps start after testAfterS)</param>
    public Tally(IReadOnlyList<Spot> spots, int runLen, int startSpot = 0, Random? rng = null,
        Func<double>? elapsed = null, double testAfterS = 660, int testLaps = 3)
    {
        _s = spots.Count > 0 ? spots : new[] { new Spot() };
        _rng = rng ?? new Random();
        Test = new TestLaps(runLen, testAfterS, testLaps, elapsed ?? (() => 0), _rng);
        _recent = _s.Select(s => s.Recent.TakeLast(Window).ToList()).ToList();
        Hint = new Hints(_recent);
        _streak = _s.Select(_ => 0).ToList();
        _height = _s.Select(_ => new List<float>()).ToList();
        Current = startSpot >= 1 && startSpot <= _s.Count ? startSpot - 1 : -1;
        if (Current < 0) Next();
    }

    int Spots => _s.Count;
    public int Reps => _clean.Count;
    public float? Median => _deg.Count == 0 ? null : _deg.OrderBy(d => d).ElementAt(_deg.Count / 2);

    /// <summary>This rep shows the head-height line: its spot has hinted reps left, and it is no test lap's.</summary>
    public bool Hinted => Test.Lap == 0 && Hint.Left(Current) > 0;

    public bool Retired(int i) => _s[i].Retired || _streak[i] >= RetireWins;

    /// <summary>1 minus his win rate over the spot's last 10 reps (at least 0.1); 0 once retired.</summary>
    public float Weight(int i) => Retired(i) ? 0f
        : _recent[i].Count == 0 ? 1f : Math.Max(Floor, 1f - (float)_recent[i].Count(w => w) / _recent[i].Count);

    /// <param name="deg">degrees off at first sight; null: not measured (or seen at the start)</param>
    /// <param name="height">crosshair height when judged; null: not judged</param>
    /// <param name="hinted">the rep showed the head-height line</param>
    public void Record(bool won, bool clean, bool heightKept, float? deg, float? height, bool hinted = false)
    {
        _clean.Add(clean);
        if (deg is { } d) _deg.Add(d);
        var r = _recent[Current];
        r.Add(won);
        if (r.Count > Window) r.RemoveAt(0);
        Hint.Played(Current, r, hinted);
        _streak[Current] = won && heightKept ? _streak[Current] + 1 : 0;
        if (height is { } h) _height[Current].Add(h);
        Test.Played(clean);
        Next();
    }

    public void Skip()
    {
        Test.Played(false);
        Next();
    }

    /// <summary>The next spot: a test lap's, else drawn by weight, never the one just played; when
    /// every other spot is retired, any of them.</summary>
    void Next()
    {
        if (Test.Pick(Spots, Retired, Current) is { } t)
        {
            Current = t;
            return;
        }
        if (Spots == 1)
        {
            Current = 0;
            return;
        }
        var w = Enumerable.Range(0, Spots).Select(i => i == Current ? 0f : Weight(i)).ToArray();
        if (w.Sum() <= 0) w = Enumerable.Range(0, Spots).Select(i => i == Current ? 0f : 1f).ToArray();
        var x = (float)_rng.NextDouble() * w.Sum();
        for (var i = 0; i < Spots; i++)
        {
            if ((x -= w[i]) < 0 && w[i] > 0)
            {
                Current = i;
                return;
            }
        }
        Current = Array.FindLastIndex(w, v => v > 0);
    }

    /// <summary>Where his crosshair sits on average at spot i, as a hint: "avg 7u LOW, raise it".</summary>
    public string Bias(int i)
    {
        if (_height[i].Count == 0) return "";
        var m = _height[i].Average();
        return Math.Abs(m) < 3f ? $"this spot: avg {Math.Abs(m):0}u, on his head"
            : $"this spot: avg {Math.Abs(m):0}u {(m < 0 ? "LOW, raise it" : "HIGH, lower it")}";
    }

    /// <summary>Kept across a hot reload (DrillCore Keep.cs).</summary>
    public sealed record Saved(List<bool> Clean, List<float> Deg, int Current, List<List<bool>>? Recent = null,
        List<int>? Streak = null, List<List<float>>? Height = null, TestLaps.Saved? Laps = null, List<int>? Hints = null);
    public Saved Save() => new(_clean.ToList(), _deg.ToList(), Current, _recent, _streak, _height, Test.Save(), Hint.Save());
    public void Load(Saved k)
    {
        _clean.AddRange(k.Clean);
        _deg.AddRange(k.Deg);
        Current = Math.Clamp(k.Current, 0, Spots - 1);
        if (k.Recent?.Count == Spots) _recent = k.Recent;
        if (k.Streak?.Count == Spots) _streak = k.Streak;
        if (k.Height?.Count == Spots) _height = k.Height;
        Test.Load(k.Laps, Spots);
        Hint.Load(k.Hints);
    }

    /// <summary>Done after `laps` rounds over the spots (0: never, the time ends it), never inside a test lap.</summary>
    public bool Done(int laps) => laps > 0 && Reps >= laps * Spots && Test.Between;

    public string Line(Spot s) => Test.Head() + $"Spot {Current + 1}/{Spots}: {s.Label}  (in the match: {s.MatchDeg:0}° off" +
        (s.Angle ? ", turn to him first)" : ")") + (Bias(Current) is { Length: > 0 } b ? $"\n{b}" : "");

    public string Footer(double secondsLeft) =>
        $"median {(Median is { } m ? $"{m:0.0}°" : "-")} · {Test.Foot()} · {DrillKit.Clock(secondsLeft)} left";
}
