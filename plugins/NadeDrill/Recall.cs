// NadeDrill: the recall lap, lineups he knows thrown blind first (review 1797683317: all 5 first
// throws were lineups already at "aim", 0 of 5 landed, 4 of them 10 to 15° off). coach.naderecall
// puts the lineups due (passed blind 1, 3, 7 days ago) first in the session, up to 4, each with
// "recall": true and "recall_n": [i, n]. Its first try is the usual one (blind, no help; a miss
// goes on up the ladder: the marks, then a blind test), only the HUD's spot line says "REVIEW 2/4"
// for "1/12", the start flash "REVIEW 2/4: blind, from memory", and its first throw's row "recall": true
// (coach.naderecall.score: review_landed of review_of).
using System.Text.Json.Serialization;

namespace NadeDrill;

public sealed partial class Spot
{
    [JsonPropertyName("recall")] public bool Recall { get; set; }
    [JsonPropertyName("recall_n")] public int[]? RecallN { get; set; }

    /// <summary>"REVIEW 2/4", or null: no recall spot.</summary>
    public string? Review => Recall && RecallN is { Length: 2 } n ? $"REVIEW {n[0]}/{n[1]}" : null;
}

public sealed partial class NadeDrill
{
    /// <summary>The HUD's spot line: a recall spot's "REVIEW 2/4 label", else Tally.Line's.</summary>
    string SpotLine(Spot s) => s.Review is { } r && _tally is { Retesting: false } ? $"{r} {s.Label}" : _tally!.Line(s);

    /// <summary>A recall spot's first try's start word, else null.</summary>
    string? RecallWord(Spot s) => s.Review is { } r && _tally is { Try: 0, Retesting: false } ? r + ": blind, from memory" : null;

    /// <summary>The row's "recall": a recall spot's first throw. `s`: the thrown spot (Current is the next one by now).</summary>
    void Recalled(Dictionary<string, object?> row, Spot s) =>
        row["recall"] = s.Recall && row.GetValueOrDefault("first") is true;
}
