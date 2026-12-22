// NadeDrill: grade a landing against where the exact angles land (review 1797863474: the Triple
// molotov burst 92.2 u from the book's centre on throws at 0.0° error, all 9 graded EDGE; Edge.CapU is
// 60 u, so that lineup could never be centred, its retest never counted and it never built a box of
// centred aims). Centre.cs's own centre needs 3 of a session's landings; this needs one, and keeps it.
// A lineup's exact land is where its first landed throw released within Exact.Deg of the angles on
// both axes (|dpitch| and |dyaw|, the row's 0.1°) burst, rushed ones left out (Rush.cs): the spot's
// "exact_land" once one is in his past rows (coach.nadeexact.mark, kept between sessions), else this
// session's first one (SameMiss.cs's SameAdd, from its rows on a hot reload too). LANDED and MISSED
// still go by the book's ring; a landing under the centred threshold of the exact land is centred too
// (Edge.cs, the book's centre still centres), so the retests, edge_held/edge_out, the box and every
// reader of the row's "grade" go by it. The row logs "exact_land" ([x, y, z], null: none) and
// "exact_dist" (null: no land or no burst). The HUD budget: nothing new on screen, the result's number
// is the graded distance (Centre.cs GradeDist) and his console says why. In a self-test only a staged
// "exact_land" or the copy flagged "exact_test" (coach.nadeexact.stage) is graded so. coach.nadeexact
// mirrors it.
using System.Text.Json.Serialization;

namespace NadeDrill;

public sealed partial class Spot
{
    /// <summary>Where his first exact landed throw of the lineup burst (coach.nadeexact.mark); null: none yet.</summary>
    [JsonPropertyName("exact_land")] public float[]? ExactLand { get; set; }

    /// <summary>Self-test: the copy graded by its session's first exact landing (coach.nadeexact.stage).</summary>
    [JsonPropertyName("exact_test")] public bool ExactTest { get; set; }
}

public static class Exact
{
    public const double Deg = 0.1;   // |dpitch| and |dyaw| from the angles he is put on

    /// <summary>[dpitch, dyaw] (the row's 0.1°) within Deg on both axes.</summary>
    public static bool On(double[] aim) => Math.Abs(aim[0]) <= Deg + 1e-9 && Math.Abs(aim[1]) <= Deg + 1e-9;
}

public sealed partial class NadeDrill
{
    readonly Dictionary<string, float[]> _exactAt = new();   // a lineup's first exact landing this session
    float[]? _exact;        // this throw's exact land (null: none)
    float? _exactDist;      // its burst from it
    bool _exactGraded;      // centred by the exact land only

    /// <summary>SameMiss.cs's SameAdd: a landed throw's land, the lineup's first exact one kept.</summary>
    void ExactAdd(string label, float[] land, double[] aim)
    {
        if (Exact.On(aim)) _exactAt.TryAdd(label, land);
    }

    /// <summary>Edge.cs's Landed: this throw's exact land, and whether its burst is centred on it.</summary>
    bool ExactCentred(float[]? land, Spot s)
    {
        _exact = s.ExactLand is { Length: 3 } e ? e : !_d.Test || s.ExactTest ? _exactAt.GetValueOrDefault(s.Label) : null;
        _exactDist = _exact is { } c && land != null ? Throw.Dist(land, c) : null;
        return _exactDist is { } d && Edge.Centred(d, s.Radius);
    }

    /// <summary>Edge.cs's Graded: the row's "exact_land" and "exact_dist", his console's line when it decided the grade.</summary>
    void ExactRow(Dictionary<string, object?> row, bool landed, Spot s)
    {
        row["exact_land"] = _exact?.Select(x => Math.Round(x, 1)).ToArray();
        row["exact_dist"] = _exactDist is { } d ? Math.Round(d, 1) : null;
        _exactGraded = landed && _exactDist is { } c && Edge.Centred(c, s.Radius) && row["dist"] is double b && !Edge.Centred((float)b, s.Radius);
        if (_exactGraded && !_ownGraded)
            _d.Console($"{s.Label}: {row["dist"]:0} u off the book's centre, {_exactDist:0} u from where your first exact throw burst: centred");
    }

    /// <summary>Centre.cs's GradeDist: the exact land's distance when it centred the landing and is the nearer one.</summary>
    float? ExactShown(bool landed, float? dist) => landed && _exactGraded && _exactDist < dist ? _exactDist : dist;
}
