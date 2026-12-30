// NadeDrill: no spare lineups, no endless blind laps (review 1797758181: the plan had 0 spares, his
// 4 Dust2 flashes were passed 3.6 minutes in, and the next 39 blind laps of them could never move
// the gate). coach.nadenospare fills the spares from the next technique first; with none, the
// session says why ("spares_why"): "next_map" (another of the drill's maps is left today): every
// spot done with NextMapMinS or more left, it ends "complete" and the coach starts the drill on the
// next map for the minutes left (coach.refill); "no_spares": the blind laps go on until every spot
// has landed at "call" this session (on its own, not on the marks), then it ends "complete". Both
// write {"event": "spares", "n": 0, "why"} first. Nothing new on the HUD.
using System.Text.Json;
using System.Text.Json.Serialization;

namespace NadeDrill;

public sealed partial class Session
{
    /// <summary>Why there are no spares (coach.nadenospare): "next_map", "no_spares" or null.</summary>
    [JsonPropertyName("spares_why")] public string? SparesWhy { get; set; }
}

public sealed partial class NadeDrill
{
    const double NextMapMinS = 300;  // less left than this: laps here, no new map for it (kuhy, 2026-12-30: "3 minutes is such an insignificant number")

    bool LastMinutes => _d.SecondsLeft() < NextMapMinS;

    public const string WhyNextMap = "next_map", WhyNoSpares = "no_spares";

    /// <summary>Every spot done, no spares: end now (true) instead of a blind lap.</summary>
    bool NoSpareEnd(Session s)
    {
        var end = s.SparesWhy switch
        {
            WhyNextMap => !LastMinutes,
            WhyNoSpares => s.Spots.Count > 0 && LandedAtCall(s) is var c && s.Spots.Where((_, i) => _tally?.Gone(i) != true).All(x => c.Contains(x.Label)),   // Gone.cs
            _ => false,
        };
        if (end) _d.Row(new Dictionary<string, object?> { ["event"] = "spares", ["n"] = 0, ["why"] = s.SparesWhy });
        return end;
    }

    /// <summary>The labels landed at "call" this session, not on the marks (its rows in results.jsonl).</summary>
    HashSet<string> LandedAtCall(Session s)
    {
        var out_ = new HashSet<string>();
        try
        {
            foreach (var ln in File.ReadLines(Path.Combine(_d.Dir, "results.jsonl")))
            {
                try
                {
                    using var doc = JsonDocument.Parse(ln);
                    var r = doc.RootElement;
                    if (r.ValueKind == JsonValueKind.Object && RowIs(r, "session", s.Id) && RowIs(r, "stage", "call")
                        && r.TryGetProperty("landed", out var l) && l.ValueKind == JsonValueKind.True
                        && !(r.TryGetProperty("shown", out var sh) && sh.ValueKind == JsonValueKind.True)
                        && r.TryGetProperty("label", out var lb) && lb.GetString() is { } label) out_.Add(label);
                }
                catch (JsonException) { }
            }
        }
        catch (IOException) { }
        return out_;
    }

    static bool RowIs(JsonElement r, string key, string want) =>
        r.TryGetProperty(key, out var v) && v.ValueKind == JsonValueKind.String && v.GetString() == want;
}
