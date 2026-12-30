// NadeDrill: a miss that bursts where an earlier one of the same lineup did (review 1797683317:
// spot 3 missed 4 times at the same point, 110 to 115 u off around 1174, 1190, with dpitch 0.2 and
// dyaw 0.1, mixed in with lands, and the landed rows had no aim logged, so neither he nor the coach
// could see what set the two apart). Every thrown row logs its aim (Bias.cs: "dpitch", "dyaw", a
// landed one too). A plain miss (result "missed": not bounced, not a sibling's lineup) within
// SameMiss.U of an earlier plain miss of its lineup this session (read from results.jsonl at load,
// a hot reload's too) puts in place of the why (Note, Drift.cs; not on a call):
// "SAME MISS AGAIN (2x): short-left" and, from the session's landed throws of the lineup,
// "your landed throws: pitch -0.1 to +0.3, this one +0.2: a hair HIGHER" (out of their range: by
// how much, "0.4° HIGHER"; none landed: "no land yet: move the aim a hair, not the jump"). The row's
// "same_miss" is that text (null: none). coach.nadeaim mirrors it and gives the review the ranges.
using System.Globalization;
using System.Text.Json;

namespace NadeDrill;

public static class SameMiss
{
    public const float U = 25f;     // units between two bursts: the same miss
    const double Hair = 0.1;        // degrees from the middle of his landed aim: none to name

    /// <summary>"short-left": the burst against the target as seen from `from` (null: no direction).</summary>
    public static string? Way(float[] from, float[] target, float[] land)
    {
        float fx = target[0] - from[0], fy = target[1] - from[1], n = MathF.Sqrt(fx * fx + fy * fy);
        float dx = land[0] - target[0], dy = land[1] - target[1];
        if (n < 1f || dx * dx + dy * dy < 1f) return null;
        (fx, fy) = (fx / n, fy / n);
        float along = dx * fx + dy * fy, side = -dx * fy + dy * fx, d = MathF.Sqrt(along * along + side * side);
        var w = new List<string>();
        if (MathF.Abs(along) >= 0.4f * d) w.Add(along < 0 ? "short" : "long");
        if (MathF.Abs(side) >= 0.4f * d) w.Add(side > 0 ? "left" : "right");
        return string.Join("-", w);
    }

    static readonly CultureInfo Inv = CultureInfo.InvariantCulture;

    /// <summary>Signed, one decimal (coach.nadeaim.num).</summary>
    public static string Num(double v) => Math.Round(v, 1) == 0 ? "0.0" : v.ToString("+0.0;-0.0", Inv);

    /// <summary>The second line: this throw's aim (rounded to 0.1) against his landed ones'.</summary>
    public static string Advice(IReadOnlyList<double[]> landed, double[] aim)
    {
        if (landed.Count == 0) return "no land yet: move the aim a hair, not the jump";
        var best = (axis: 0, off: 0.0, outside: false);
        for (var i = 0; i < 2; i++)
        {
            double lo = landed.Min(a => a[i]), hi = landed.Max(a => a[i]), v = aim[i];
            var o = v > hi ? v - hi : v < lo ? v - lo : 0;
            var mid = v - (lo + hi) / 2;
            if (o != 0 && (!best.outside || Math.Abs(o) > Math.Abs(best.off))) best = (i, o, true);
            else if (!best.outside && Math.Abs(mid) > Math.Abs(best.off)) best = (i, mid, false);
        }
        var (k, off, outside) = best;
        double l = landed.Min(a => a[k]), h = landed.Max(a => a[k]);
        var word = k == 0 ? (off > 0 ? "HIGHER" : "LOWER") : (off > 0 ? "more RIGHT" : "more LEFT");
        var fix = outside ? $"{Math.Abs(off).ToString("0.0", Inv)}° {word}" : Math.Abs(off) < Hair ? "the same aim: change it a hair, not the jump" : $"a hair {word}";
        return $"your landed throws: {(k == 0 ? "pitch" : "yaw")} {Num(l)} to {Num(h)}, this one {Num(aim[k])}: {fix}";
    }
}

public sealed partial class NadeDrill
{
    readonly Dictionary<string, List<float[]>> _missAt = new();    // a lineup's plain misses' bursts this session
    readonly Dictionary<string, List<double[]>> _landAim = new();  // its landed throws' [dpitch, dyaw]
    string? _same;   // this throw's SAME MISS text (null: none)

    static double? Dbl(JsonElement r, string k) => r.TryGetProperty(k, out var v) && v.ValueKind == JsonValueKind.Number ? v.GetDouble() : null;

    /// <summary>On load: this session's rows so far (a hot reload's), each lineup's misses and landed aims.</summary>
    void SameLoad()
    {
        _missAt.Clear();
        _landAim.Clear();
        _centAim.Clear();   // LandBox.cs
        _missAim.Clear();   // Edge.cs
        _onBook.Clear();   // Centre.cs
        _exactAt.Clear();   // Exact.cs
        _nearAt.Clear();
        _knifeLog.Clear();   // KnifeBack.cs
        _upLand.Clear();   // UpRange.cs
        _stoodLand.Clear();   // StandFix.cs
        _same = null;
        var f = Path.Combine(_d.Dir, "results.jsonl");
        if (_d.Session is not { } s || !File.Exists(f)) return;
        foreach (var line in File.ReadLines(f))
        {
            try
            {
                using var doc = JsonDocument.Parse(line);
                var r = doc.RootElement;
                if (r.ValueKind != JsonValueKind.Object || Rush.Row(r) || !r.TryGetProperty("session", out var id) || id.ValueKind != JsonValueKind.String
                    || id.GetString() != s.Id || !r.TryGetProperty("label", out var lb) || lb.ValueKind != JsonValueKind.String) continue;
                var land = r.TryGetProperty("land", out var l) && l.ValueKind == JsonValueKind.Array && l.GetArrayLength() == 3
                    ? l.EnumerateArray().Select(c => c.GetSingle()).ToArray() : null;
                var res = r.TryGetProperty("result", out var x) && x.ValueKind == JsonValueKind.String ? x.GetString() : null;
                SameAdd(lb.GetString()!, res, land, OwnFramed(lb.GetString()!, r, Dbl(r, "dpitch") is { } p && Dbl(r, "dyaw") is { } y ? new[] { p, y } : null),
                    r.TryGetProperty("grade", out var g) && g.ValueKind == JsonValueKind.String && g.GetString() == "centred",
                    r.TryGetProperty("why", out var w) && w.ValueKind == JsonValueKind.String ? w.GetString() : null);
                NearAdd(lb.GetString()!, land, Is(r, "exact_near"));   // Exact.cs
                FragileAdd(lb.GetString()!, r);   // Fragile.cs
                UpAdd(lb.GetString()!, KnifeLog.Is(r, "landed"), Dbl(r, "vz"));   // UpRange.cs
            }
            catch (Exception e) when (e is JsonException or InvalidOperationException or FormatException) { }
        }
    }

    void SameAdd(string label, string? result, float[]? land, double[]? aim, bool centred, string? why)
    {
        if (result == "missed" && land != null) Get(_missAt, label).Add(land);
        if (result == "landed" && aim != null) Get(_landAim, label).Add(aim);
        if (result == "landed" && aim != null && centred) Get(_centAim, label).Add(aim);   // LandBox.cs
        if (result is "missed" or "bounced" && aim != null && Edge.AimMiss(why)) Get(_missAim, label).Add(aim);   // Edge.cs
        if (result == "landed" && aim != null && land != null) CentreAdd(label, land, aim);   // Centre.cs
        if (result == "landed" && aim != null && land != null) ExactAdd(label, land, aim);   // Exact.cs
    }

    static List<T> Get<T>(Dictionary<string, List<T>> d, string k) => d.TryGetValue(k, out var v) ? v : d[k] = new List<T>();

    /// <summary>The row's "same_miss" (see the file), then the throw joins its lineup's.</summary>
    void Repeated(Dictionary<string, object?> row, Spot s)
    {
        _same = null;
        row["box_from"] = _boxFrom;   // LandBox.cs (null: no aim)
        _boxFrom = null;
        if (row["rush"] is true)   // Rush.cs: not his aim
        {
            row["same_miss"] = null;
            return;
        }
        var land = row["land"] is double[] d ? d.Select(c => (float)c).ToArray() : null;
        var aim = row["dpitch"] is double p && row["dyaw"] is double y ? new[] { p, y } : null;
        var result = row["result"] as string;
        if (result == "missed" && land != null && _missAt.TryGetValue(s.Label, out var ms)
            && ms.Count(m => Throw.Dist(m, land) <= SameMiss.U) is > 0 and var n)
        {
            var way = SameMiss.Way(_releasePos ?? s.Pos ?? s.Land, s.Land, land);
            _same = $"SAME MISS AGAIN ({n + 1}x){(way is { Length: > 0 } w ? ": " + w : "")}"
                    + (aim != null ? "\n" + SameMiss.Advice(_landAim.GetValueOrDefault(s.Label) ?? new(), aim) : "");
        }
        row["same_miss"] = _same;
        SameAdd(s.Label, result, land, aim, row["grade"] as string == "centred", row["why"] as string);
    }
}
