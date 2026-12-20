// NadeDrill: old bias lines expire and name their lineup (review 1797758181: "your blind misses:
// 3/3 HIGH" stayed on the HUD for about 25 laps with no new miss, then switched to LEFT; a stale
// warning teaches him to ignore the line). Bias.Line shows nothing once Clean blind throws in a
// row landed since its newest counted miss (a big miss breaks the run; a miss without its error is
// not among his blind throws), or once that miss is more than StaleS old (wall clock; a row
// without "t", the self-test's staged misses, never goes stale). The line names the lineup most of
// the misses going its way came from (a tie: the newest one's) by Short(): "A Car Bottom Flash:
// 3 misses HIGH (avg 1°): check the height anchor", "+ 1 more" after it when they came from more
// lineups. It still replaces the technique line (the HUD budget). coach.nadestale does the same.
using System.Text.Json;
using System.Text.RegularExpressions;

namespace NadeDrill;

public static class BiasStale
{
    public const int Clean = 8;
    public const double StaleS = 600;

    /// <summary>The label of `lineup` ("map|label") without its notes in brackets and its side:
    /// "CT A Car Bottom Flash(Pistol Round Setup) (stand still, left click)" -> "A Car Bottom Flash".</summary>
    public static string Short(string lineup)
    {
        var label = lineup[(lineup.IndexOf('|') + 1)..];
        var name = Regex.Replace(string.Join(' ', Regex.Replace(label, @"\([^)]*\)", " ").Split(' ', StringSplitOptions.RemoveEmptyEntries)), @"^(CT|T) ", "");
        return name.Length > 0 ? name : label;
    }

    /// <summary>Clean landed in a row after the newest small miss of `throws`, or it is over StaleS old at `now`.</summary>
    public static bool Expired(IReadOnlyList<Blind> throws, double now)
    {
        var last = throws.Select((b, i) => (b, i)).Last(x => x.b.Small);
        int run = 0, best = 0;
        foreach (var b in throws.Skip(last.i + 1))
        {
            run = b.Err == null ? run + 1 : 0;
            best = Math.Max(best, run);
        }
        return best >= Clean || last.b.T is { } t && now - t > StaleS;
    }

    /// <summary>Session `id`'s blind throws in `results` (oldest first): a self-test reads its staged
    /// throws from TaughtFrom, so a hot reload needs these too, or its landed run starts over.</summary>
    public static List<Blind> Session(string results, string id)
    {
        var got = new List<Blind>();
        if (!File.Exists(results)) return got;
        foreach (var line in File.ReadLines(results))
        {
            try
            {
                using var doc = JsonDocument.Parse(line);
                var r = doc.RootElement;
                if (r.ValueKind == JsonValueKind.Object && r.TryGetProperty("session", out var s) && s.ValueKind == JsonValueKind.String
                    && s.GetString() == id && Bias.Row(r) is { } b) got.Add(b);
            }
            catch (JsonException) { }
        }
        return got;
    }

    /// <summary>"A Car Bottom Flash + 1 more: 3 misses" over `way`, the misses going the line's way (oldest first).</summary>
    public static string Named(IReadOnlyList<Blind> way)
    {
        var count = way.GroupBy(b => Short(b.Lineup)).ToDictionary(g => g.Key, g => g.Count());
        var top = count.Values.Max();
        var name = way.Select(b => Short(b.Lineup)).Last(n => count[n] == top);
        var more = count.Count > 1 ? $" + {count.Count - 1} more" : "";
        return $"{name}{more}: {way.Count} miss{(way.Count > 1 ? "es" : "")}";
    }
}
