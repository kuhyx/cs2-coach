// NadeDrill: a miss his aim doesn't explain (review 1797862708: B Window HE missed 262 to 378 u
// off with 1.2 to 4.2° of aim error while 7.5° of error had landed, and the HUD said "aim 1° HIGHER"
// or "aim 2° LOWER": fixes inside his own landed range, so they told him nothing). At the release
// his aim is held against the lineup's landed range this session: the box of its centred landings
// (LandBox.cs, LandBox.CentredMin or more), else of all its landings (SameMiss.cs's _landAim, as
// many), each axis widened by Fragile.Slack. Inside it the why gets no aim part (Model.cs Why: an
// empty box fix), and a plain miss ("missed": not a wall bounce, not another lineup's) that nothing
// else explains (no STOOD part, no release or technique part, the mouse on its angle) says
// "BOUNCED 328" in place of "MISSED 328", with no second line (no SAME MISS aim advice either).
// Every row of a plain aimed miss says "aim_in_range" true/false (null: no range yet, no aim, or
// not a plain miss); once a lineup has Fragile.N such misses in range this session (a hot reload
// reads them back) its rows say "fragile" true and his console says so. coach.nadefragile then
// compares his feet ("stand_off", StandOff.cs) on its landed and in-range missed throws: a spot's
// "stand_tol" (units) tightens the STOOD part's limit (StandOff.Say) when his missed feet sat
// further off than the landed ones, else the plan serves another way to the same landing.
// HUD budget: no new line; the result's word changes, its number stays. Self-test: every row says
// "fragile_rule_ok", the rule replayed on B Window's numbers (coach.nadefragile.checks).
using System.Text.Json;
using System.Text.Json.Serialization;

namespace NadeDrill;

public sealed partial class Spot
{
    /// <summary>Units off Pos past which the why names his feet (coach.nadefragile); null: StandOff.Say.</summary>
    [JsonPropertyName("stand_tol")] public float? StandTol { get; set; }
}

public static class Fragile
{
    public const double Slack = 2.0;   // degrees past his landed range that still count as inside it
    public const int N = 3;            // in-range misses of a lineup in a session: bounce-fragile
    public const string Word = "BOUNCED";

    /// <summary>The landed range's aims: the centred ones when there are LandBox.CentredMin, else all landed ones as many; null: none.</summary>
    public static IReadOnlyList<double[]>? Range(IReadOnlyList<double[]>? centred, IReadOnlyList<double[]>? landed) =>
        centred is { Count: >= LandBox.CentredMin } ? centred : landed is { Count: >= LandBox.CentredMin } ? landed : null;

    /// <summary>`aim` ([dpitch, dyaw]) inside `range`'s box, or within Slack of its edge, on both axes.</summary>
    public static bool In(IReadOnlyList<double[]> range, double[] aim) =>
        Enumerable.Range(0, 2).All(k => aim[k] >= range.Min(a => a[k]) - Slack && aim[k] <= range.Max(a => a[k]) + Slack);

    /// <summary>A plain miss's word is BOUNCED: its aim in range, its why empty, the mouse on its angle.</summary>
    public static bool Says(bool? inRange, string why, bool drifted) => inRange == true && why == "" && !drifted;

    /// <summary>The rule replayed on made-up aims (B Window's: landings -7.5..2.0 pitch, -1.7..4.9 yaw).</summary>
    public static bool RuleOk()
    {
        var landed = new List<double[]> { new[] { -7.5, -1.7 }, new[] { 2.0, 4.9 }, new[] { 0.0, 0.0 } };
        var centred = new List<double[]> { new[] { 0.0, 0.0 }, new[] { 0.5, 0.5 }, new[] { 0.2, 0.1 } };
        return Range(landed.Take(2).ToList(), landed) == landed && Range(centred, landed) == centred && Range(null, landed.Take(2).ToList()) == null
            && In(landed, new[] { 1.2, 0.7 }) && In(landed, new[] { -2.1, -0.3 }) && In(landed, new[] { 3.9, 6.8 }) && !In(landed, new[] { 4.2, 0.4 })
            && !In(centred, new[] { -2.1, -0.3 }) && Says(true, "", false) && !Says(true, "STOOD 9 u LEFT of the spot ring", false)
            && !Says(true, "", true) && !Says(false, "", false) && !Says(null, "", false);
    }
}

public sealed partial class NadeDrill
{
    readonly Dictionary<string, int> _fragileN = new();   // a lineup's in-range misses this session
    bool? _inRange;    // this throw's aim in its lineup's landed range, at the release (null: no range or no aim)
    bool _bounced;     // this miss's word is BOUNCED (SelfFlash.cs Word, Drift.cs Note)

    /// <summary>At the release: the box fix (LandBox.cs BoxFix), "" when the aim is in the landed range.</summary>
    string? RangeFix(Spot s, float[]? aim)
    {
        var fix = BoxFix(s, aim);
        _inRange = aim != null && Fragile.Range(_centAim.GetValueOrDefault(s.Label), _landAim.GetValueOrDefault(s.Label)) is { } r
            ? Fragile.In(r, new[] { Math.Round(aim[0], 1), Math.Round(aim[1], 1) }) : null;   // the row's, rounded to 0.1
        return _inRange == true || KnifeNear(s, aim) ? "" : fix;   // Knife.cs
    }

    /// <summary>The row's "aim_in_range", "fragile" and "fragile_rule_ok"; sets this result's word.</summary>
    void Fragiled(Dictionary<string, object?> row, Spot s)
    {
        var inRange = row["result"] as string == "missed" && row["rush"] is not true && row["dpitch"] != null ? _inRange : null;
        _inRange = null;
        row["aim_in_range"] = inRange;
        if (inRange == true && (_fragileN[s.Label] = _fragileN.GetValueOrDefault(s.Label) + 1) == Fragile.N)
            _d.Console($"{s.Label}: {Fragile.N} misses with the aim in your landed range: bounce-fragile, the review checks your feet");
        row["fragile"] = _fragileN.GetValueOrDefault(s.Label) >= Fragile.N | Knifed(row, s);   // Knife.cs
        row["fragile_rule_ok"] = Fragile.RuleOk();
        _bounced = row["knife_edge"] is true || Fragile.Says(inRange, _why, _drift is { } d && Drift.Text(d) != null);
    }

    /// <summary>SameLoad: a hot reload's in-range misses count again.</summary>
    void FragileAdd(string label, JsonElement r)
    {
        if (r.TryGetProperty("aim_in_range", out var v) && v.ValueKind == JsonValueKind.True) _fragileN[label] = _fragileN.GetValueOrDefault(label) + 1;
        KnifeAdd(label, r);   // Knife.cs
    }
}
