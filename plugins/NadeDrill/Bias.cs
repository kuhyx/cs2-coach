// NadeDrill: his aim bias over his last blind misses (review 1797596074: all 3 blind misses that
// day were low, 3.7°, 44.3° and 27.0°, and left, 6.3°, 9.8° and 2.1°, and "44.3° up" read like
// where he aimed). A miss's why is the fix (Model.cs Spot.Why: "aim 44° HIGHER, 10° more RIGHT"),
// and every missed row logs the signed error at the release, "dpitch" and "dyaw": his angles less
// the lineup's in the game's angles (pitch + is down, yaw + is left), so dpitch > 0 he aimed LOW
// (aim higher), dyaw > 0 he aimed LEFT (aim more right); null on a landed or stuck row.
// The plugin keeps his last Bias.Last blind misses (view blind, not shown, not target_suspect, not
// a sibling's lineup), read from results.jsonl at load (every session's, a hot reload's too; the
// self-test's staged rows), each new one added. Once Bias.Min or more of them and Bias.Share
// share a direction, a blind throw's HUD says it in place of the technique line (the HUD budget):
// "your blind misses: 3/3 LOW (avg 25°): check the height anchor"; the row's "bias" is the line
// shown on its throw. coach.nadebias does the same over the session's rows for the review.
using System.Text.Json;

namespace NadeDrill;

public static class Bias
{
    public const int Last = 10, Min = 3;
    public const float Share = 0.7f, Deg = 0.5f;   // Deg: within it no direction (Spot.Why's)

    static float Wrap(float d) => (d % 360f + 540f) % 360f - 180f;

    /// <summary>[dpitch, dyaw] of his angles at the release against the lineup's; null without them.</summary>
    public static float[]? Of(Spot s, float pitch, float yaw) =>
        s.Ang is { Length: 2 } a ? new[] { pitch - a[0], Wrap(yaw - a[1]) } : null;

    /// <summary>A row of results.jsonl that is a blind miss with its error: [dpitch, dyaw].</summary>
    public static float[]? Miss(JsonElement r)
    {
        bool Is(string k, JsonValueKind v) => r.TryGetProperty(k, out var x) && x.ValueKind == v;
        if (r.ValueKind != JsonValueKind.Object || !r.TryGetProperty("view", out var v) || v.ValueKind != JsonValueKind.String
            || v.GetString() != "blind" || !Is("landed", JsonValueKind.False) || Is("shown", JsonValueKind.True)
            || Is("suspect", JsonValueKind.True) || Is("wrong_lineup", JsonValueKind.String)
            || !Is("dpitch", JsonValueKind.Number) || !Is("dyaw", JsonValueKind.Number)) return null;
        return new[] { (float)r.GetProperty("dpitch").GetDouble(), (float)r.GetProperty("dyaw").GetDouble() };
    }

    /// <summary>His last Last blind misses in `results` (oldest first); none without the file.</summary>
    public static List<float[]> Read(string results)
    {
        var got = new List<float[]>();
        if (!File.Exists(results)) return got;
        foreach (var line in File.ReadLines(results))
        {
            try
            {
                using var doc = JsonDocument.Parse(line);
                if (Miss(doc.RootElement) is { } m) got.Add(m);
            }
            catch (JsonException) { }
        }
        return got.Skip(Math.Max(0, got.Count - Last)).ToList();
    }

    /// <summary>"your blind misses: 3/3 LOW (avg 25°): check the height anchor" when Share or more of
    /// `misses` (Min or more) went one way past Deg, the axis with the bigger mean if both; else null.
    /// avg: the signed mean over all of them.</summary>
    public static string? Line(IReadOnlyList<float[]> misses)
    {
        var n = misses.Count;
        if (n < Min) return null;
        string? best = null;
        var top = -1f;
        foreach (var (i, plus, minus, anchor) in new[] { (0, "LOW", "HIGH", "height"), (1, "LEFT", "RIGHT", "side") })
        {
            var mean = misses.Average(m => m[i]);
            var (p, q) = (misses.Count(m => m[i] > Deg), misses.Count(m => m[i] < -Deg));
            var k = Math.Max(p, q);
            if (k < Share * n || MathF.Abs(mean) <= top) continue;
            (best, top) = ($"{k}/{n} {(p >= q ? plus : minus)} (avg {MathF.Abs(mean):0}°): check the {anchor} anchor", MathF.Abs(mean));
        }
        return best is { } t ? "your blind misses: " + t : null;
    }
}

public sealed partial class NadeDrill
{
    List<float[]> _misses = new();   // his last Bias.Last blind misses' [dpitch, dyaw]
    float[]? _aim;                   // this throw's [dpitch, dyaw] at the release (null: not thrown)

    /// <summary>On load: his last blind misses from the rows (a self-test's: its staged ones).</summary>
    void BiasLoad() => _misses = _d.Session is { } s && (s.Test ? s.TaughtFrom : Path.Combine(_d.Dir, "results.jsonl")) is { } f
        ? Bias.Read(f) : new();

    /// <summary>The bias line on a blind throw (Bias.Line), else null.</summary>
    string? BiasLine() => _view == "blind" && !_shown ? Bias.Line(_misses) : null;

    /// <summary>The HUD's last line: the bias on a blind throw in place of the technique (Technique.cs).</summary>
    string LastLine(Spot s) => BiasLine() is { } b ? "\n" + b : TechLine(s);

    /// <summary>The throw's row with its signed error on a miss ("dpitch", "dyaw") and the bias line
    /// it showed ("bias"); a blind miss joins his last misses after (not before: the row's is the line he saw).</summary>
    Dictionary<string, object?> Aimed(Dictionary<string, object?> row, bool landed)
    {
        var aim = landed ? null : _aim;
        row["dpitch"] = aim is { } a ? Math.Round(a[0], 1) : null;
        row["dyaw"] = aim is { } b ? Math.Round(b[1], 1) : null;
        row["bias"] = BiasLine();
        if (aim != null && _view == "blind" && !_shown && row.GetValueOrDefault("suspect") is not true && _wrong == null)
        {
            _misses.Add(new[] { (float)Math.Round(aim[0], 1), (float)Math.Round(aim[1], 1) });
            if (_misses.Count > Bias.Last) _misses.RemoveAt(0);
        }
        Helped(row);   // Help.cs: the next try's help, by the size of this miss
        return row;
    }
}
