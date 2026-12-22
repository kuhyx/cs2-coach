// NadeDrill: a lineup that never lands centred comes back in every lap (review 1797769308: Jungle
// landed 4 of 4 on the edge, always 1.5 to 3.5° low, left on edge_out unpassed and got no rep in
// the 4 laps, while Market Window, landed centred, was lapped 4 times). A lineup of this session
// whose row said "edge_out", or that had WeakEdges or more edge landings ("grade": "edge") while
// none was centred, is weak until its last two throws both burst centred (a tagged self-flash
// lineup's only with his turn, Turn.cs: "turn_away" with "turned" true); then it is healed and
// laps as a passed one. Fill() (Spare.cs) serves the weak ones first in every lap, each a counted
// first throw (Promote.cs: "first": true, "retest": false, "promoted": false, no stage move), its
// row "weak": true and "weak_fix": the fix from the mean [dpitch, dyaw] of its edge landings
// (Edge.Fix, "aim 2.3° HIGHER"; his aim right: its last edge text). HUD: that fix replaces the
// instruction word, "BLIND: aim 2.3° HIGHER", nothing added; each lap's weak ones go to his
// console. Kept across a hot reload. coach.nadeweak mirrors it.
using System.Text.Json;

namespace NadeDrill;

public sealed partial class Tally
{
    /// <summary>The weak spots of the laps (Weak.cs), kept across a hot reload.</summary>
    public HashSet<int> WeakSpots { get; set; } = new();
    /// <summary>This visit is a weak spot's lap rep: a counted first throw, no stage move.</summary>
    public bool WeakLap => Retesting && _lapRetest && WeakSpots.Contains(Current);
    /// <summary>The last Rep()'s: the row's "weak".</summary>
    public bool RowWeak { get; private set; }
}

public sealed partial class NadeDrill
{
    public const int WeakEdges = 3;   // edge landings with none centred: weak
    Dictionary<string, string?>? _weakFix;   // the flagged lineups' fixes (null: read the rows again)

    /// <summary>A lineup's throws this session: flagged (left on the edge), its last two centred, its fix.</summary>
    public sealed class WeakRun
    {
        public bool Flagged, Last, Before;
        public int Edges, Centred, N;
        public double P, Y;
        public string? Edge;
        public bool Healed => Last && Before;
        public string? Fix => (N > 0 ? global::NadeDrill.Edge.Fix(new[] { P / N, Y / N }) : null) ?? Edge;

        /// <summary>One throw row of the lineup.</summary>
        public void Add(JsonElement r)
        {
            var grade = Str(r, "grade");
            if (grade == "edge")
            {
                Edges++;
                if (Num(r, "dpitch") is { } p && Num(r, "dyaw") is { } y) (P, Y, N) = (P + p, Y + y, N + 1);
                Edge = Str(r, "edge") ?? Edge;
            }
            if (grade == "centred") Centred++;
            var ok = grade == "centred" && (!Is(r, "turn_away") || Is(r, "turned"));
            (Before, Last) = (Last, ok);
            Flagged |= Is(r, "edge_out") || Edges >= WeakEdges && Centred == 0;
        }
    }

    static bool Is(JsonElement r, string k) => r.TryGetProperty(k, out var v) && v.ValueKind == JsonValueKind.True;
    static string? Str(JsonElement r, string k) => r.TryGetProperty(k, out var v) && v.ValueKind == JsonValueKind.String ? v.GetString() : null;
    static double? Num(JsonElement r, string k) => r.TryGetProperty(k, out var v) && v.ValueKind == JsonValueKind.Number ? v.GetDouble() : null;

    /// <summary>This session's throws (results.jsonl), by label: the shown ones left out.</summary>
    Dictionary<string, WeakRun> WeakRead(Session s)
    {
        var runs = new Dictionary<string, WeakRun>();
        try
        {
            foreach (var ln in File.ReadLines(Path.Combine(_d.Dir, "results.jsonl")))
            {
                try
                {
                    using var doc = JsonDocument.Parse(ln);
                    var r = doc.RootElement;
                    if (r.ValueKind != JsonValueKind.Object || Str(r, "session") != s.Id || Str(r, "label") is not { } l
                        || !r.TryGetProperty("landed", out _) || Is(r, "shown")) continue;
                    if (!runs.TryGetValue(l, out var run)) runs[l] = run = new WeakRun();
                    run.Add(r);
                }
                catch (JsonException) { }
            }
        }
        catch (IOException) { }
        _weakFix = runs.Where(p => p.Value.Flagged).ToDictionary(p => p.Key, p => p.Value.Fix);
        return runs;
    }

    /// <summary>Fill()'s lap: the weak spots first, then the passed and the healed ones (none passed: every spot).</summary>
    List<int> WeakFirst(Session s, HashSet<string> passed)
    {
        var runs = WeakRead(s);
        var (weak, rest) = (new List<int>(), new List<int>());
        for (var i = 0; i < s.Spots.Count; i++)
        {
            var l = s.Spots[i].Label;
            var run = runs.GetValueOrDefault(l);
            if (run is { Flagged: true } && !passed.Contains(l)) (run.Healed ? rest : weak).Add(i);
            else if (passed.Count == 0 || passed.Contains(l)) rest.Add(i);
        }
        _tally!.WeakSpots = weak.ToHashSet();
        if (weak.Count > 0) _d.Console("Weak lineups first this lap: " + string.Join("; ", weak.Select(i => $"{s.Spots[i].Label} ({FixOf(s.Spots[i].Label) ?? "centred"})")));
        return weak.Concat(rest).ToList();
    }

    string? FixOf(string label) => (_weakFix ?? (_d.Session is { } s ? (WeakRead(s), _weakFix).Item2 : null))?.GetValueOrDefault(label);

    /// <summary>The HUD's instruction word on a weak lap rep: its fix, "BLIND: aim 2.3° HIGHER" (null: none, or flying).</summary>
    string? WeakHint() => _tally is { WeakLap: true } && _phase != Phase.Flying && Current is { } s && FixOf(s.Label) is { } f
        ? $"{(_view == "call" ? "CALL" : "BLIND")}: {f}" : null;

    /// <summary>The throw row's "weak" and "weak_fix", then Turn.cs's fields.</summary>
    Dictionary<string, object?> Weak(Dictionary<string, object?> row)
    {
        row["weak"] = _tally!.RowWeak;
        row["weak_fix"] = _tally.RowWeak && row["label"] is string l ? FixOf(l) : null;
        return Nudged(Turned(row));   // Turn.cs, CallNudge.cs
    }
}
