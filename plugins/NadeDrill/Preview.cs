// NadeDrill: end the laps that cannot count (review 1797759620: 24 blind laps of 5 lineups, 119
// retests, every one landed, none counted or served as a call; "first throws 0/5 needed" the whole
// 16 minutes, then he left 273 s early). After DeadLaps laps in a row (the last ones) whose every rep
// landed and none was a counted throw or a call (a row "retest": true, view not "call"; rows of the
// session in results.jsonl, so whatever makes a lap rep count, Tally's promotion included, keeps the
// laps alive), Fill() stops lapping: with another map left today (session "more_maps", coach.refill)
// it ends "complete" and the coach starts the drill there; else the session's "previews" (the lineups
// of the next technique, never thrown, not unlocked yet; coach.nadenospare) join its spots once,
// "PREVIEW crouch throws: BLIND" in place of the HUD's instruction word, and when they are used up
// and the laps are dead again it ends "complete". Both write {"event": "spares", "n", "why":
// "dead_laps", "laps"} first. Nothing new on the HUD: the label replaces the instruction line's text.
using System.Text.Json;
using System.Text.Json.Serialization;
using CounterStrikeSharp.API;

namespace NadeDrill;

public sealed partial class Session
{
    /// <summary>The next technique's never-thrown lineups, held back for laps that cannot count (coach.nadespare).</summary>
    [JsonPropertyName("previews")] public List<Spot> Previews { get; set; } = new();
    /// <summary>Another map of the drill is left today (coach.refill.more).</summary>
    [JsonPropertyName("more_maps")] public bool MoreMaps { get; set; }
    /// <summary>Laps in a row that cannot count before the laps stop (the self-test: 1).</summary>
    [JsonPropertyName("dead_laps")] public int DeadLapsMax { get; set; } = 3;
}

public sealed partial class Spot
{
    /// <summary>The technique of a lineup not unlocked yet, "crouch throws"; null: a plain one.</summary>
    [JsonPropertyName("preview")] public string? Preview { get; set; }

    /// <summary>The HUD's instruction word, a preview's labelled: "PREVIEW crouch throws: BLIND".</summary>
    public string Previewed(string word) => Preview is { Length: > 0 } p ? $"PREVIEW {p}: {word}" : word;
}

public sealed partial class NadeDrill
{
    public const string WhyDeadLaps = "dead_laps";

    /// <summary>The blind laps just done cannot count: the last DeadLapsMax laps all landed, none counted.</summary>
    bool DeadLaps(Session s)
    {
        if (_tally == null || s.DeadLapsMax < 1) return false;
        var rows = SessionRows(s);
        var laps = Enumerable.Range(0, rows.Count).Where(i => rows[i].Lap).ToList();
        if (laps.Count < s.DeadLapsMax) return false;
        var window = rows.Skip(laps[laps.Count - s.DeadLapsMax]).Where(r => !r.Lap).ToList();
        return window.Count > 0 && window.All(r => r.Landed && !r.Counted);
    }

    /// <summary>`Fill` when its laps are dead: true: the previews go in and the session goes on.</summary>
    bool DeadFill(Session s)
    {
        if (!s.MoreMaps && s.Previews.Count > 0 && _tally!.SparesIn < s.Spares.Count + s.Previews.Count && _d.SecondsLeft() > MinLeftS)
        {
            s.Spots.AddRange(s.Previews);
            _tally.Grow(s.Previews.Count);
            _d.Row(new Dictionary<string, object?> { ["event"] = "spares", ["n"] = s.Previews.Count, ["preview"] = true, ["left_s"] = Math.Round(_d.SecondsLeft()) });
            return true;
        }
        _d.Row(new Dictionary<string, object?> { ["event"] = "spares", ["n"] = 0, ["why"] = WhyDeadLaps, ["laps"] = s.DeadLapsMax });
        return false;
    }

    record SessionRow(bool Lap, bool Landed, bool Counted);

    /// <summary>The session's rows in results.jsonl that are a lap event or a throw.</summary>
    List<SessionRow> SessionRows(Session s)
    {
        var rows = new List<SessionRow>();
        try
        {
            foreach (var ln in File.ReadLines(Path.Combine(_d.Dir, "results.jsonl")))
            {
                try
                {
                    using var doc = JsonDocument.Parse(ln);
                    var r = doc.RootElement;
                    if (r.ValueKind != JsonValueKind.Object || !RowIs(r, "session", s.Id)) continue;
                    if (RowIs(r, "event", "lap")) rows.Add(new SessionRow(true, false, false));
                    else if (r.TryGetProperty("landed", out var l) && l.ValueKind is JsonValueKind.True or JsonValueKind.False)
                        rows.Add(new SessionRow(false, l.ValueKind == JsonValueKind.True,
                            !(r.TryGetProperty("retest", out var t) && t.ValueKind == JsonValueKind.True) || RowIs(r, "view", "call")));
                }
                catch (JsonException) { }
            }
        }
        catch (IOException) { }
        return rows;
    }
}
