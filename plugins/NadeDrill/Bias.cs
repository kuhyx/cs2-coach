// NadeDrill: his aim bias over his last blind misses (review 1797596074: all 3 blind misses that
// day were low, 3.7°, 44.3° and 27.0°, and left, 6.3°, 9.8° and 2.1°, and "44.3° up" read like
// where he aimed). A miss's why is the fix (Model.cs Spot.Why: "aim 44° HIGHER, 10° more RIGHT"),
// and every missed row logs the signed error at the release, "dpitch" and "dyaw": his angles less
// the lineup's in the game's angles (pitch + is down, yaw + is left), so dpitch > 0 he aimed LOW
// (aim higher), dyaw > 0 he aimed LEFT (aim more right); null on a stuck row (since review
// 1797683317 a landed row logs it too: SameMiss.cs compares a miss with his landed aim).
// The plugin keeps his blind throws (view blind, not shown, not target_suspect, not a sibling's
// lineup; a landed one or a miss with its error), read from results.jsonl at load (every session's,
// a hot reload's too; the self-test's staged rows), each new one added. Only his last Bias.Last
// misses under Bias.Small degrees off (hypot(dpitch, dyaw)) count as bias (review 1797683317: "3/4
// HIGH (avg 5°)" on a first throw that went 12° LOW; that day's first throws missed 15 high, 15
// high, 10 low and 12 low on 4 lineups: pictures he did not know, no height habit). Once Bias.Min
// or more of them from Bias.Lineups or more lineups and Bias.Share share a direction, a blind
// throw's HUD says it in place of the technique line (the HUD budget): "A Car Bottom Flash: 3 misses
// LOW (avg 4°): check the height anchor", until it expires (BiasStale.cs). A blind first throw whose last blind throw of that lineup
// missed by more than Bias.Small shows Bias.Fresh there instead ("NEW PICTURE: ..."); one landed
// since, it is no new picture. The row's "bias" is the line shown on its throw. coach.nadebias does
// the same over the session's rows for the review.
using System.Text.Json;
using DrillCore;

namespace NadeDrill;

/// <summary>A blind throw of `Lineup` ("map|label"): its [dpitch, dyaw], null if it landed; T: its unix time (BiasStale.cs).</summary>
public readonly record struct Blind(string Lineup, float[]? Err, double? T = null, string? Cls = null)   // Cls: BiasClass.Of its nade
{
    public bool Small => Err is { } e && MathF.Sqrt(e[0] * e[0] + e[1] * e[1]) < Bias.Small;
    public bool Big => Err != null && !Small;
}

public static class Bias
{
    public const int Last = 10, Min = 3, Lineups = 2;
    public const float Share = 0.75f, Deg = 0.5f, Small = 6f;   // Deg: within it no direction (Spot.Why's)
    public const string Fresh = "NEW PICTURE: name your height and side anchors first";

    static float Wrap(float d) => (d % 360f + 540f) % 360f - 180f;

    public static string Key(string? map, string? label) => $"{map}|{label}";

    /// <summary>[dpitch, dyaw] of his angles at the release against the lineup's; null without them.</summary>
    public static float[]? Of(Spot s, float pitch, float yaw) =>
        s.Ang is { Length: 2 } a ? new[] { pitch - a[0], Wrap(yaw - a[1]) } : null;

    /// <summary>A row of results.jsonl that is a blind throw: landed, or a miss with its error.</summary>
    public static Blind? Row(JsonElement r)
    {
        bool Is(string k, JsonValueKind v) => r.TryGetProperty(k, out var x) && x.ValueKind == v;
        string? Str(string k) => r.TryGetProperty(k, out var x) && x.ValueKind == JsonValueKind.String ? x.GetString() : null;
        if (r.ValueKind != JsonValueKind.Object || Rush.Row(r) || Str("view") != "blind" || Is("shown", JsonValueKind.True)
            || Is("suspect", JsonValueKind.True) || Is("wrong_lineup", JsonValueKind.String)) return null;
        var (key, cls) = (Key(Str("map"), Typos.Fix(Str("label"))), BiasClass.Of(Str("nade")));   // Typos.cs, BiasClass.cs
        double? t = Is("t", JsonValueKind.Number) ? r.GetProperty("t").GetDouble() : null;
        if (Is("landed", JsonValueKind.True)) return new Blind(key, null, t, cls);
        if (!Is("landed", JsonValueKind.False) || !Is("dpitch", JsonValueKind.Number) || !Is("dyaw", JsonValueKind.Number)) return null;
        return new Blind(key, new[] { (float)r.GetProperty("dpitch").GetDouble(), (float)r.GetProperty("dyaw").GetDouble() }, t, cls);
    }

    /// <summary>His blind throws in `results` (oldest first); none without the file.</summary>
    public static List<Blind> Read(string results)
    {
        var got = new List<Blind>();
        if (!File.Exists(results)) return got;
        foreach (var line in File.ReadLines(results))
        {
            try
            {
                using var doc = JsonDocument.Parse(line);
                if (Row(doc.RootElement) is { } b) got.Add(b);
            }
            catch (JsonException) { }
        }
        return got;
    }

    /// <summary>"A Car Bottom Flash: 3 misses LOW (avg 4°): check the height anchor" when, of his last Last
    /// misses under Small (Min or more, from Lineups or more lineups), Share or more went one way past
    /// Deg, the axis with the bigger mean if both; else null, or once expired at unix time `now`
    /// (BiasStale.cs: the lineup named, old lines dropped). avg: the signed mean over all of them.</summary>
    public static string? Line(IReadOnlyList<Blind> throws, double now)
    {
        var small = throws.Where(b => b.Small).TakeLast(Last).ToList();
        var misses = small.Select(b => b.Err!).ToList();
        var n = misses.Count;
        if (n < Min || small.Select(b => b.Lineup).Distinct().Count() < Lineups || BiasStale.Expired(throws, now)) return null;
        string? best = null;
        var top = -1f;
        foreach (var (i, plus, minus, anchor) in new[] { (0, "LOW", "HIGH", "height"), (1, "LEFT", "RIGHT", "side") })
        {
            var mean = misses.Average(m => m[i]);
            var (p, q) = (misses.Count(m => m[i] > Deg), misses.Count(m => m[i] < -Deg));
            var k = Math.Max(p, q);
            if (k < Share * n || MathF.Abs(mean) <= top) continue;
            var way = small.Where(b => (p >= q ? b.Err![i] : -b.Err![i]) > Deg).ToList();
            (best, top) = ($"{BiasStale.Named(way)} {(p >= q ? plus : minus)} (avg {MathF.Abs(mean):0}°): check the {anchor} anchor", MathF.Abs(mean));
        }
        return best;
    }

    /// <summary>His last blind throw of `lineup` missed by Small or more: a picture he does not know.</summary>
    public static bool New(IReadOnlyList<Blind> throws, string lineup) => throws.LastOrDefault(b => b.Lineup == lineup) is { Big: true };
}

public sealed partial class NadeDrill
{
    List<Blind> _blind = new();   // his blind throws, every session's
    float[]? _aim;                // this throw's [dpitch, dyaw] at the release (null: not thrown)

    /// <summary>On load: his blind throws from the rows (a self-test's: its staged ones), and this
    /// session's misses and landed aims so far (SameMiss.cs).</summary>
    void BiasLoad()
    {
        _blind = _d.Session is { } s && (s.Test ? s.TaughtFrom : Path.Combine(_d.Dir, "results.jsonl")) is { } f
            ? Bias.Read(f) : new();
        if (_d.Session is { Test: true } t) _blind.AddRange(BiasStale.Session(Path.Combine(_d.Dir, "results.jsonl"), t.Id));   // a hot reload (BiasStale.cs)
        OwnLoad(); SameLoad();   // OwnPic.cs first
    }

    /// <summary>On a blind throw of `label`: Bias.Fresh on a first throw of a picture he missed big,
    /// else the bias line (Bias.Line); else null.</summary>
    string? BiasLine(string label, bool first, string nade) => _view != "blind" || _shown ? null
        : first && Bias.New(_blind, Bias.Key(_d.Session?.Map, label)) ? Bias.Fresh : BiasClass.Line(_blind, DrillKit.Now(), BiasClass.Of(nade));

    /// <summary>The HUD's last line: the bias on a blind throw in place of the technique (Technique.cs).</summary>
    string LastLine(Spot s) => BiasLine(s.Label, _tally is { Try: 0, Retesting: false }, s.Nade) is { } b ? "\n" + b : TechLine(s);

    /// <summary>The throw's row with its signed error ("dpitch", "dyaw", landed or not) and the bias line
    /// it showed ("bias"); a blind throw joins his throws after (not before: the row's is the line he saw).
    /// `s`: the throw's spot (not Current: Record has moved on when the spot is done).</summary>
    Dictionary<string, object?> Aimed(Dictionary<string, object?> row, bool landed, Spot s)
    {
        var aim = _aim;
        var rush = Hasty(row, aim, landed);   // Rush.cs: no part of his aim
        row["dpitch"] = aim is { } a ? Math.Round(a[0], 1) : null;
        row["dyaw"] = aim is { } b ? Math.Round(b[1], 1) : null;
        var label = row.GetValueOrDefault("label") as string;
        row["bias"] = BiasLine(label ?? "", row.GetValueOrDefault("first") is true, s.Nade);
        Graded(row, landed, s);   // Edge.cs
        Repeated(row, s);   // SameMiss.cs
        Stood(row, landed, s);   // StandOff.cs
        Fragiled(row, s);   // Fragile.cs
        Upped(row, landed, s);   // UpRange.cs
        FirstBounced(row, s);   // FirstBounce.cs
        if (!rush && (landed || aim != null) && _view == "blind" && !_shown && row.GetValueOrDefault("suspect") is not true && _wrong == null)
            _blind.Add(new Blind(Bias.Key(_d.Session?.Map, label),
                                 !landed && aim is { } e ? new[] { (float)Math.Round(e[0], 1), (float)Math.Round(e[1], 1) } : null, DrillKit.Now(), BiasClass.Of(s.Nade)));
        Helped(row);   // Help.cs: the next try's help, by the size of this miss
        Recalled(row, s);   // Recall.cs
        row["suspect_cleared"] = _cleared;   // SuspectLift.cs
        SelfBlind(row);   // SelfFlash.cs
        Settled(row);   // Held.cs
        StartedOff(row);   // StartOff.cs
        Owned(row, s);   // OwnPic.cs
        Switched(row, landed, s);   // TechSwitch.cs
        Told(row, s);   // NadeDrill.Big.cs
        Refound(row, s);   // Refind.cs
        Proved(row, s);   // Proven.cs: last, the row's aims in the book's frame
        return row;
    }
}
