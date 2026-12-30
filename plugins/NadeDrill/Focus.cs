// NadeDrill: one map until it is mastered (review 1798458821; kuhy, 2026-12-28: "first let mem aster ONE map (like
// dust 2) ONCE i master it lets move to another one"). coach.nadefocus keeps every smokes session on that map; here
// only how far he is, the session's "mastered" ("Dust2: 3 of 11 mastered"): once, at the session's first throw (he is
// in by then), to his console (`~`), never the HUD, with one {"event": "mastered", "line"} row. A build that took the
// session over mid-way (a hot reload) does not say it again.
using System.Text.Json.Serialization;

namespace NadeDrill;

public sealed partial class Session
{
    /// <summary>"Dust2: 3 of 11 mastered" (coach.nadefocus.line), or null.</summary>
    [JsonPropertyName("mastered")] public string? Mastered { get; set; }
}

public sealed partial class NadeDrill
{
    string? _masteredFor;   // the session it was said in

    void SayMastered()
    {
        if (_d.TookOver || _d.Session is not { Mastered: { } line } s || _masteredFor == s.Id) return;
        _masteredFor = s.Id;
        _d.Console(line);
        _d.Row(new Dictionary<string, object?> { ["event"] = "mastered", ["line"] = line });
    }
}
