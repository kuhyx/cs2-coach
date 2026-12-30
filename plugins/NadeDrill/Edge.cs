// NadeDrill: how close to the centre a landing burst (review 1797758181: T B Rush landed 65 to 69 u
// off, yaw 3° off the book, for about 30 laps and counted clean every time; he fixed the yaw only
// once the bias line said so. Car Bottom the other way: landings 9 to 12 u off, about 0.2° from
// a 291 u miss). A landing is "centred" within Edge.Share of the ring's radius, at most Edge.CapU
// units (a flash's ring is 250 u: half of it would call T B Rush's 68 u centred), else "edge".
// The HUD budget: nothing new on screen. An edge landing's result word is EDGE for LANDED
// ("EDGE · 68 off") and the line a miss's why takes (Drift.cs Note) names the bigger aim error at
// the release, "aim 3.1° more RIGHT" (none past Edge.Min: none). A landing (centred or edge) whose
// aim sits within Edge.Near of a missed aim of its lineup this session (missed or bounced, from
// SameMiss.cs's rows; not a sibling's lineup) says instead "EDGE: 0.2° from a miss, aim 0.5° LOWER",
// away from that miss on its bigger axis. A miss whose why has a jump, release-timing or click part
// is no such miss (review 1798456040: a jumped CT Spawn throw had the right aim, and 7 of his 10
// centred landings after it were told to move off that aim). The row's "grade" is centred|edge (null: no landing),
// its "edge" that text (null: none). A retest counts as landed only if it is centred (Retest.cs,
// coach.nadescore.retests). coach.nadeedge mirrors it and gives the review the counts and gaps.
using System.Globalization;

namespace NadeDrill;

public static class Edge
{
    public const float Share = 0.5f, CapU = 60f;   // centred: under Share x the ring, at most CapU units
    public const double Near = 0.5;                // degrees from a missed aim: on the edge of a miss
    public const double Min = 0.5;                 // the smallest aim error named (Spot.Why's)
    static readonly CultureInfo Inv = CultureInfo.InvariantCulture;

    public static bool Centred(float dist, float radius) => dist < MathF.Min(Share * radius, CapU);

    /// <summary>The miss was the aim's to explain: its why has no jump, release-timing or click part
    /// (Release.Parts, TechHint).</summary>
    public static bool AimMiss(string? why) => why == null
        || !(why.Contains("u/s") || why.Contains(" the jump") || why.Contains("click, the lineup:"));

    static (int k, double v) Big(double p, double y) => Math.Abs(y) > Math.Abs(p) ? (1, y) : (0, p);

    static string F(double v) => Math.Abs(v).ToString("0.0", Inv);

    /// <summary>An edge landing's fix from his [dpitch, dyaw] (pitch + aim higher, yaw + aim more
    /// right): the bigger one, "aim 3.1° more RIGHT"; null when it is Min or less.</summary>
    public static string? Fix(double[] aim)
    {
        var (k, v) = Big(aim[0], aim[1]);
        if (Math.Abs(v) <= Min) return null;
        return $"aim {F(v)}° " + (k == 0 ? (v > 0 ? "HIGHER" : "LOWER") : (v > 0 ? "more RIGHT" : "more LEFT"));
    }

    static double Gap(double[] a, double[] b) => Math.Sqrt((a[0] - b[0]) * (a[0] - b[0]) + (a[1] - b[1]) * (a[1] - b[1]));

    /// <summary>"EDGE: 0.2° from a miss, aim 0.5° LOWER": `aim` within Near of the nearest of
    /// `missed`, the fix away from it; null: none that near.</summary>
    public static string? NearMiss(IReadOnlyList<double[]> missed, double[] aim)
    {
        if (missed.Count == 0) return null;
        var m = missed.MinBy(x => Gap(x, aim))!;
        var gap = Gap(m, aim);
        if (gap > Near + 1e-9) return null;
        var (k, v) = Big(aim[0] - m[0], aim[1] - m[1]);
        var text = $"EDGE: {gap.ToString("0.0", Inv)}° from a miss";
        if (Math.Abs(v) < 0.05) return text;   // a miss had this very aim: no way to name
        return text + $", aim {F(Near)}° " + (k == 0 ? (v > 0 ? "LOWER" : "HIGHER") : (v > 0 ? "more LEFT" : "more RIGHT"));
    }
}

public sealed partial class NadeDrill
{
    readonly Dictionary<string, List<double[]>> _missAim = new();   // its aim misses' aims this session (SameMiss.cs)
    bool _centred = true;   // this throw's grade
    string? _edge;          // this landing's line (null: none)

    /// <summary>EndThrow's: within the ring (a landing), and its grade for the retest's count.</summary>
    bool Landed(float? dist, Spot s, float[]? land)
    {
        var own = OwnCentred(land, s);   // Centre.cs: or centred on where the lineup really lands
        var landed = dist is { } e && e <= s.Radius;
        var exact = ExactCentred(land, s, landed);   // Exact.cs: or centred on where the exact angles land
        _centred = landed && (Edge.Centred(dist!.Value, s.Radius) || own || exact);
        _tally!.Centred = _centred;
        return landed;
    }

    /// <summary>The row's "grade" and "edge" (see the file), before the throw joins its lineup's.</summary>
    void Graded(Dictionary<string, object?> row, bool landed, Spot s)
    {
        var aim = row["dpitch"] is double p && row["dyaw"] is double y ? new[] { p, y } : null;
        _edge = !landed || aim == null ? null : EdgeStoodLine(landed, aim, s)   // EdgeStood.cs
            ?? Edge.NearMiss(_missAim.GetValueOrDefault(s.Label) ?? new(), aim) ?? (_centred ? null : Edge.Fix(aim));
        row["grade"] = landed ? (_centred ? "centred" : "edge") : null;
        CentreRow(row, landed, s);   // Centre.cs
        ExactRow(row, landed, s);   // Exact.cs
        (row["edge"], row["edge_held"], row["edge_out"]) = (_edge, _tally!.EdgeHeld, _tally.EdgeOut);   // Clean.cs
    }
}
