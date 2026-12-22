// NadeDrill: a knife-edge lineup's near-perfect miss doesn't reset his ladder (review 1797863474:
// Under Balcony molotov took 21 of his 76 throws; three blind misses were only 0.2 to 0.45° off the
// book's angles, 214, 329 and 192 u off, one told "height OK · side OK", and each sent him back to
// the marks). A plain miss ("missed": not a wall bounce, not another lineup's), not shown, not a
// retest or a promoted rep, with his aim at the release within Knife.Deg of the book's angles on
// both axes, his feet within Knife.Feet of the spot (StandOff.cs), nothing else in its why (no
// STOOD, release or technique part) and the mouse on its angle, of a lineup that already landed
// this session from an aim within Knife.Deg (the angles are proven: a miss at an angle that never
// landed says nothing about the lineup), is knife-edge: it says "BOUNCED 214" (Fragile.Word) with no
// second line, its why has no aim part (Fragile.cs RangeFix: the 0.4° fix told him nothing), the
// ladder holds (Tally.Record: no try, no level, no streak moves), it is no first throw (the row's
// "first" false, no picture after it) and his console names the aim and feet. At most Knife.N a
// lineup a session: the Knife.N-th tags it fragile (the row's "fragile", Fragile.cs), the review lists
// it and the next plan serves another way to the same landing (coach.nadefragile: his feet were on
// the spot, so the verdict is "swap"); a later one counts as any miss. Every row logs "aim_01", its
// aim to 0.01°, "knife_edge" and "knife_rule_ok" (the rule replayed, coach.nadeknife.checks).
// HUD budget / one sentence: no new line; the result's word is BOUNCED, the next line the same rung's.
using System.Text.Json;

namespace NadeDrill;

public static class Knife
{
    public const double Deg = 0.5;   // degrees off the book's angles, each axis
    public const float Feet = 2f;    // units off the spot
    public const int N = 2;          // knife-edge misses of a lineup in a session: fragile

    /// <summary>`aim` ([dpitch, dyaw]) within Deg of the book's angles on both axes.</summary>
    public static bool Near(float[]? aim) => aim is { Length: 2 } a && Math.Abs(a[0]) <= Deg && Math.Abs(a[1]) <= Deg;

    /// <summary>A plain miss is knife-edge: the angle `proven`, the aim near, the feet (`off`, [dx, dy]) on the spot, no other why, no drift.</summary>
    public static bool Is(bool proven, float[]? aim, float[]? off, string why, bool drifted) =>
        proven && Near(aim) && off is { Length: 2 } o && MathF.Sqrt(o[0] * o[0] + o[1] * o[1]) <= Feet && why == "" && !drifted;

    /// <summary>The rule replayed on made-up throws (Under Balcony's misses: 0.4/-0.2°, 0.1/-0.3°, -0.2/-0.1°).</summary>
    public static bool RuleOk()
    {
        float[] on = { 0.5f, 0.3f };
        return Is(true, new[] { 0.4f, -0.2f }, on, "", false) && Is(true, new[] { -0.2f, -0.1f }, new[] { 1.4f, -1.4f }, "", false)
            && !Is(false, new[] { 0.1f, -0.3f }, on, "", false) && !Is(true, new[] { 0.6f, 0f }, on, "", false)
            && !Is(true, new[] { 0f, -0.51f }, on, "", false) && !Is(true, new[] { 0.1f, 0.1f }, new[] { 2.5f, 0f }, "", false)
            && !Is(true, new[] { 0.1f, 0.1f }, null, "", false) && !Is(true, null, on, "", false)
            && !Is(true, new[] { 0.1f, 0.1f }, on, "JUMPTHROW: you didn't jump (up 0 u/s)", false) && !Is(true, new[] { 0.1f, 0.1f }, on, "", true);
    }
}

public sealed partial class Tally
{
    bool _knife;

    /// <summary>Before Record: this throw is a knife-edge miss (Knife.cs).</summary>
    public void KnifeEdge(bool on) => _knife = on;

    /// <summary>Record's early exit for a knife-edge miss: it counts as a throw, nothing else.</summary>
    bool KnifeThrow()
    {
        var k = _knife;
        _knife = false;
        return k;
    }
}

public sealed partial class NadeDrill
{
    readonly Dictionary<string, int> _knifeN = new();   // a lineup's knife-edge misses this session
    readonly HashSet<string> _knifeOk = new();         // lineups landed this session from an aim within Knife.Deg
    bool _knife;   // this throw is a knife-edge miss

    /// <summary>RangeFix: no aim fix on an aim within Knife.Deg of a lineup proven this session.</summary>
    bool KnifeNear(Spot s, float[]? aim) => _knifeOk.Contains(s.Label) && Knife.Near(aim);

    /// <summary>EndThrow, before Record (after Wrong): this throw is knife-edge; Tally.Record then moves nothing.</summary>
    bool KnifeEdge(Spot s, bool landed, float[]? land)
    {
        var off = s.Pos is { Length: 3 } p && _feet is { } f ? StandOff.Of(f, p) : null;
        _knife = !landed && !_shown && _tally is { Retesting: false } && Result(landed, land, s) == "missed"
                 && _knifeN.GetValueOrDefault(s.Label) < Knife.N
                 && Knife.Is(_knifeOk.Contains(s.Label), _aim, off, _why, _drift is { } d && Drift.Text(d) != null);
        _tally?.KnifeEdge(_knife);
        if (_knife && _aim is { } a && off is { } o)
            _d.Console($"{s.Label}: knife-edge miss, aim {a[0]:0.00}° / {a[1]:0.00}° off the book, feet {MathF.Sqrt(o[0] * o[0] + o[1] * o[1]):0.0} u off the spot: the ladder holds, not counted");
        return _knife;
    }

    /// <summary>Fragiled: the row's "aim_01", "knife_edge", "knife_rule_ok"; true once the lineup is knife-fragile.</summary>
    bool Knifed(Dictionary<string, object?> row, Spot s)
    {
        row["aim_01"] = _aim is { } a ? new[] { Math.Round(a[0], 2), Math.Round(a[1], 2) } : null;
        row["knife_edge"] = _knife;
        row["knife_rule_ok"] = Knife.RuleOk();
        if (row["landed"] is true && row["shown"] is false && Knife.Near(_aim)) _knifeOk.Add(s.Label);
        if (_knife)
        {
            row["first"] = false;
            if ((_knifeN[s.Label] = _knifeN.GetValueOrDefault(s.Label) + 1) == Knife.N)
                _d.Console($"{s.Label}: {Knife.N} knife-edge misses, aim and feet on the book: fragile, the next plan serves another way to its landing");
        }
        _knife = false;
        return _knifeN.GetValueOrDefault(s.Label) >= Knife.N;
    }

    /// <summary>SameLoad: forget the session's before a hot reload reads it back.</summary>
    void KnifeClear()
    {
        _knifeN.Clear();
        _knifeOk.Clear();
    }

    /// <summary>FragileAdd: a hot reload's knife-edge misses and proven angles count again.</summary>
    void KnifeAdd(string label, JsonElement r)
    {
        if (r.TryGetProperty("knife_edge", out var k) && k.ValueKind == JsonValueKind.True) _knifeN[label] = _knifeN.GetValueOrDefault(label) + 1;
        if (r.TryGetProperty("landed", out var l) && l.ValueKind == JsonValueKind.True && r.TryGetProperty("shown", out var sh) && sh.ValueKind == JsonValueKind.False
            && r.TryGetProperty("aim_01", out var a) && a.ValueKind == JsonValueKind.Array && a.GetArrayLength() == 2
            && Knife.Near(a.EnumerateArray().Select(c => c.GetSingle()).ToArray())) _knifeOk.Add(label);
    }
}
