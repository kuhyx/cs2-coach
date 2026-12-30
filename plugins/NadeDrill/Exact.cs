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
// "exact_land" or the copy flagged "exact_test" (coach.nadeexact.stage) is graded so.
// With no exact land yet, a landing whose aim was on the mark (within Exact.NearDeg on both axes, his
// feet on the spot: no STOOD part, EdgeStood.cs) lends its burst until an exact one lands, and an on-the-
// mark or exact landing with nothing to be graded by is graded by its own burst, so it is centred (review
// 1798458821: B Doors From Upper Tunnels left the session on three edge landings, 74, 56 and 49 u; the
// last was 0.0° and 0.15° off the angles, 49 u from the book's centre with the limit at 45). Of his 256
// other landings within 0.3° in lineups with an exact land, 249 burst under the centred threshold of it.
// Exact.At is the order. The HUD's number stays the book's distance on a landing graded by its own burst.
// The row's "exact_near" says it was on the mark (a hot reload reads it), the spot's that its "exact_land"
// is such a lent one, "exact_rule_ok" replays B Doors. coach.nadeexact mirrors it.
using System.Text.Json.Serialization;

namespace NadeDrill;

public sealed partial class Spot
{
    /// <summary>Where his first exact landed throw of the lineup burst (coach.nadeexact.mark); null: none yet.</summary>
    [JsonPropertyName("exact_land")] public float[]? ExactLand { get; set; }

    /// <summary>ExactLand is a lent one, from a landing on the mark (Exact.NearDeg): the first exact one replaces it.</summary>
    [JsonPropertyName("exact_near")] public bool ExactNear { get; set; }

    /// <summary>Self-test: the copy graded by its session's first exact landing (coach.nadeexact.stage).</summary>
    [JsonPropertyName("exact_test")] public bool ExactTest { get; set; }
}

public static class Exact
{
    public const double Deg = 0.1;       // |dpitch| and |dyaw| from the angles he is put on
    public const double NearDeg = 0.3;   // the same: his aim was on the mark
    public const float TestDeg = 0.2f;   // self-test: the bot's view off on the "exact_test" copy's first try

    static bool In(double[] aim, double deg) => Math.Abs(aim[0]) <= deg + 1e-9 && Math.Abs(aim[1]) <= deg + 1e-9;

    /// <summary>[dpitch, dyaw] (the row's 0.1°) within Deg on both axes.</summary>
    public static bool On(double[] aim) => In(aim, Deg);

    /// <summary>The same within NearDeg.</summary>
    public static bool Near(double[] aim) => In(aim, NearDeg);

    /// <summary>The point a throw is graded by (null: none): the lineup's exact land, `own` (this landing's
    /// burst, null when it was not on the mark) if its aim was exact, the lent land, `own`.</summary>
    public static float[]? At(float[]? exact, float[]? lent, float[]? own, double[]? aim) =>
        exact ?? (own != null && aim != null && On(aim) ? own : lent ?? own);

    /// <summary>The rule on B Doors' three landings, then a lent land used and replaced.</summary>
    public static bool RuleOk()
    {
        float[] a = { -1291.9f, 2254.3f, 3.3f }, b = { -1311.5f, 2281.9f, 4.9f }, c = { -1300.3f, 2283f, 5.3f };
        double[] third = { 0.0, 0.2 }, exact = { 0.1, 0.0 };
        return !Near(new[] { 0.5, 0.3 }) && !Near(new[] { -0.5, 0.4 }) && Near(third) && !On(third) && On(exact)
            && At(null, null, null, third) == null && At(null, null, c, third) == c
            && At(null, c, b, third) == c && At(null, c, b, exact) == b && At(a, c, b, exact) == a;
    }
}

public sealed partial class NadeDrill
{
    readonly Dictionary<string, float[]> _exactAt = new();   // a lineup's first exact landing this session
    readonly Dictionary<string, float[]> _nearAt = new();    // its first landing on the mark: the lent one
    float[]? _exact;        // the point this throw is graded by (null: none)
    float? _exactDist;      // its burst from it
    bool _exactGraded;      // centred by the exact land only
    bool _onMark;           // this landing's aim was on the mark, his feet on the spot

    /// <summary>SameMiss.cs's SameAdd: a landed throw's land, the lineup's first exact one kept.</summary>
    void ExactAdd(string label, float[] land, double[] aim)
    {
        if (Exact.On(aim)) _exactAt.TryAdd(label, land);
    }

    /// <summary>A landing on the mark (SameMiss.cs's SameLoad: a row's "exact_near"): the lineup's first one kept.</summary>
    void NearAdd(string label, float[]? land, bool near)
    {
        if (near && land != null) _nearAt.TryAdd(label, land);
    }

    /// <summary>Edge.cs's Landed: the point this throw is graded by, and whether its burst is centred on it.</summary>
    bool ExactCentred(float[]? land, Spot s, bool landed)
    {
        var aim = _aim is { } a ? new[] { Math.Round(a[0], 1), Math.Round(a[1], 1) } : null;   // as the row's
        var on = !_d.Test || s.ExactTest;
        _onMark = on && landed && land != null && aim != null && Exact.Near(aim) && EdgeStood.Part(_why) == null;
        var given = s.ExactLand is { Length: 3 } e ? e : null;
        var exact = given != null && !s.ExactNear ? given : on ? _exactAt.GetValueOrDefault(s.Label) : null;
        _exact = Exact.At(exact, given ?? (on ? _nearAt.GetValueOrDefault(s.Label) : null), _onMark ? land : null, aim);
        NearAdd(s.Label, land, _onMark);
        _exactDist = _exact is { } c && land != null ? Throw.Dist(land, c) : null;
        return _exactDist is { } d && Edge.Centred(d, s.Radius);
    }

    /// <summary>Edge.cs's Graded: the row's "exact_land" and "exact_dist", his console's line when it decided the grade.</summary>
    void ExactRow(Dictionary<string, object?> row, bool landed, Spot s)
    {
        row["exact_land"] = _exact?.Select(x => Math.Round(x, 1)).ToArray();
        row["exact_dist"] = _exactDist is { } d ? Math.Round(d, 1) : null;
        (row["exact_near"], row["exact_rule_ok"]) = (_onMark, Exact.RuleOk());
        _exactGraded = landed && _exactDist is { } c && Edge.Centred(c, s.Radius) && row["dist"] is double b && !Edge.Centred((float)b, s.Radius);
        if (_exactGraded && !_ownGraded)
            _d.Console($"{s.Label}: {row["dist"]:0} u off the book's centre, "
                       + (_exactDist > 0 ? $"{_exactDist:0} u from where your first exact throw burst: centred" : "your aim was on the mark: centred"));
    }

    /// <summary>Centre.cs's GradeDist: the exact land's distance when it centred the landing and is the nearer one (0: its own burst).</summary>
    float? ExactShown(bool landed, float? dist) => landed && _exactGraded && _exactDist > 0 && _exactDist < dist ? _exactDist : dist;
}
