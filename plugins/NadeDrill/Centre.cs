// NadeDrill: grade a landing against where the lineup really lands (review 1797862708: "T Default
// Molotov From Long (jumpthrow)" landed 9 of 9 EDGE, 99.8 to 100.9 u off, every burst within a few
// units of [1030, 2385, 126], his aim 0 to 0.6° from the book; "T A Car Molotov" 9 of 9 EDGE at 112 u,
// aim within 0.1°: the book's target is not where these lineups burst, so his best throws could never
// be centred and every retest counted as no land). LANDED and MISSED still go by the book's ring.
// When Centre.Min or more of this session's earlier landings of the lineup, each released within
// Centre.AimDeg of the angles he is put on (hypot(dpitch, dyaw), the row's 0.1°) and each an edge one
// against the book (Edge.Centred's threshold or more), burst together (the land with the most others
// under that threshold of it, itself counted, the earliest on a tie), their mean is his own centre: a
// landing under the threshold of it is centred too (Edge.cs), so retests (Retest.cs), edge_held and
// edge_out (Clean.cs), the box of his centred aims (LandBox.cs) and every other reader of the row's
// "grade" go by it. Session only, as SameMiss.cs's. The row logs "centre" ([x, y, z], null: none) and
// "centre_dist" (null: no centre or no burst); the HUD budget: nothing new on screen, the result's
// number is the graded distance ("LANDED 3", SelfFlash.cs Word) and his console says why. In a
// self-test only the copy flagged "centre_test" (coach.nadecentre.stage) is graded so: the other
// copies' exact throws must stay edge. coach.nadecentre mirrors it.
using System.Text.Json.Serialization;

namespace NadeDrill;

public sealed partial class Spot
{
    /// <summary>Self-test: the copy graded by its own centre (coach.nadecentre.stage).</summary>
    [JsonPropertyName("centre_test")] public bool CentreTest { get; set; }
}

public static class Centre
{
    public const int Min = 3;           // near-book edge landings bursting together
    public const double AimDeg = 0.5;   // from the angles he is put on

    /// <summary>The mean of the biggest group (Min or more) of `lands` that are edge landings of the
    /// ring at `target` with `radius`, each under the centred threshold of the group's first; null: none.</summary>
    public static float[]? Of(IReadOnlyList<float[]>? lands, float[] target, float radius)
    {
        var t = MathF.Min(Edge.Share * radius, Edge.CapU);
        var off = (lands ?? Array.Empty<float[]>()).Where(l => Throw.Dist(l, target) is var d && d >= t && d <= radius).ToList();
        var best = off.Select(l => off.Where(m => Throw.Dist(l, m) < t).ToList()).MaxBy(g => g.Count);
        return best is { Count: >= Min } g ? Enumerable.Range(0, 3).Select(i => g.Average(x => x[i])).ToArray() : null;
    }

    /// <summary>[dpitch, dyaw] (the row's 0.1°) within AimDeg of the angles.</summary>
    public static bool OnBook(double[] aim) => Math.Sqrt(aim[0] * aim[0] + aim[1] * aim[1]) <= AimDeg + 1e-9;
}

public sealed partial class NadeDrill
{
    readonly Dictionary<string, List<float[]>> _onBook = new();   // a lineup's landings this session aimed within Centre.AimDeg
    float[]? _centre;      // this throw's own centre (null: none)
    float? _centreDist;    // its burst from it
    bool _ownGraded;       // centred by its own centre only

    /// <summary>SameMiss.cs's SameAdd: a landing joins its lineup's, aimed within AimDeg.</summary>
    void CentreAdd(string label, float[] land, double[] aim)
    {
        if (Centre.OnBook(aim)) Get(_onBook, label).Add(land);
    }

    /// <summary>Edge.cs's Landed: this throw's own centre, and whether its burst is centred on it.</summary>
    bool OwnCentred(float[]? land, Spot s)
    {
        _centre = !_d.Test || s.CentreTest ? Centre.Of(_onBook.GetValueOrDefault(s.Label), s.Land, s.Radius) : null;
        _centreDist = _centre is { } c && land != null ? Throw.Dist(land, c) : null;
        return _centreDist is { } d && Edge.Centred(d, s.Radius);
    }

    /// <summary>Graded's: the row's "centre" and "centre_dist", his console's line when it decided the grade.</summary>
    void CentreRow(Dictionary<string, object?> row, bool landed, Spot s)
    {
        row["centre"] = _centre?.Select(x => Math.Round(x, 1)).ToArray();
        row["centre_dist"] = _centreDist is { } d ? Math.Round(d, 1) : null;
        _ownGraded = landed && _centreDist is { } c && Edge.Centred(c, s.Radius) && row["dist"] is double b && !Edge.Centred((float)b, s.Radius);
        if (_ownGraded)
            _d.Console($"{s.Label}: {row["dist"]:0} u off the book's centre, {_centreDist:0} u from where your {Centre.Min}+ exact throws burst: centred");
    }

    /// <summary>The result's number: the graded distance (SelfFlash.cs Word).</summary>
    float? GradeDist(bool landed, float? dist) => ExactShown(landed, landed && _ownGraded ? _centreDist : dist);   // Exact.cs
}
