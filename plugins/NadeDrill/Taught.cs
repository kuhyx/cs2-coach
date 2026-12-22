// NadeDrill: a lineup he never landed is never thrown blind first (review 1797593309: a
// session served all 94 Dust2 lineups at "aim", each seen once, so every counted first throw
// was a guess at one never taught: 0/41). coach.nadeplan gives "aim" or "call" only after
// landed throws; a spot that says so with no landed row of his on this map in results.jsonl
// (an older coach's session) is "learn": its first visit on the exact angles, not counted.
// A test session runs it only with staged rows (Session.TaughtFrom, coach.nadetest): the e2e
// stages a lineup at "aim" with no landed row and checks it is thrown at "learn".
using System.Text.Json;

namespace NadeDrill;

public static class Taught
{
    /// <summary>Labels with a landed row on `map` before session `sid`.</summary>
    public static HashSet<string> Landed(string results, string map, string sid)
    {
        var got = new HashSet<string>();
        if (!File.Exists(results)) return got;
        foreach (var line in File.ReadLines(results))
        {
            try
            {
                using var doc = JsonDocument.Parse(line);
                var r = doc.RootElement;
                if (r.ValueKind == JsonValueKind.Object && Str(r, "map") == map && Str(r, "session") != sid
                    && r.TryGetProperty("landed", out var l) && l.ValueKind == JsonValueKind.True && Str(r, "label") is { } k)
                    got.Add(Typos.Fix(k)!);   // an older label, its typo fixed since (Typos.cs)
            }
            catch (JsonException) { }
        }
        return got;
    }

    static string? Str(JsonElement r, string k) =>
        r.TryGetProperty(k, out var v) && v.ValueKind == JsonValueKind.String ? v.GetString() : null;

    /// <summary>Every spot past "learn" he never landed goes back to "learn"; how many did.</summary>
    public static int Check(Session s, string results)
    {
        var landed = Landed(results, s.Map, s.Id);
        var n = 0;
        foreach (var x in s.Spots.Where(x => x.Stage != "learn" && !landed.Contains(x.Label)))
        {
            x.Stage = "learn";
            n++;
        }
        return n;
    }
}
