// NadeDrill: the jump judged by the throws he landed this session (review 1798458821: three misses on A Short
// From Outside Long said "released 31 ms before the jump (up 137 to 147 u/s, the lineup's 280)", on a lineup he
// had landed four times by then at 125 to 186 u/s; "vz_ok" (Release.cs, coach.nadevz) is written when the
// session is planned, so a lineup learned today had none). Every landed jumped throw's speed up ("vz") is kept by
// lineup, read back from the session's rows after a hot reload (SameMiss.cs's SameLoad). From the UpRange.Min-th
// on, their min and max are the lineup's range when the plan gave none and widen the plan's when it did; the
// release then names the jump only outside it (Release.Parts, VzTol). A miss freed of the jump that way is BOUNCED
// (Fragile.cs, Knife.cs); its second sentence is the way back into the box of his centred landings (LandBox.cs),
// "height OK · 0.1° more RIGHT", none inside it: over his sessions 2 of 109 throws inside that box missed, 13 of 79
// under 0.5° outside it. The row's why stays empty; it logs "vz_ok", the range its throw was judged by (null: none),
// "vz_fix", that sentence (null: not shown), and "vz_rule_ok", the rule replayed on that day's numbers.
namespace NadeDrill;

public static class UpRange
{
    public const int Min = 3;           // landed throws this session before they count (coach.nadevz.MIN)
    public const double Jumped = 50.0;  // u/s up: a throw under it did not jump (coach.nadevz.JUMPED)

    /// <summary>[min, max] u/s up: the plan's range (null: none) and this session's `landed` speeds, Min or more.</summary>
    public static float[]? Of(float[]? plan, IReadOnlyCollection<float>? landed) =>
        landed is not { Count: >= Min } ? plan
        : plan is { Length: 2 } p ? new[] { MathF.Min(p[0], landed.Min()), MathF.Max(p[1], landed.Max()) }
        : new[] { landed.Min(), landed.Max() };

    /// <summary>The way back into the box of his `centred` landings for a miss at `aim` ([dpitch, dyaw]); null: too few of them, or inside it.</summary>
    public static string? Fix(IReadOnlyList<double[]>? centred, float[] aim) =>
        LandBox.Fix(centred, new[] { Math.Round(aim[0], 1), Math.Round(aim[1], 1) }, LandBox.CentredMin) is { } fix && fix.Contains('°') ? fix : null;

    /// <summary>The rule, Release.Parts and the fix replayed on A Short's throws.</summary>
    public static bool RuleOk()
    {
        float[] day = { 186f, 125f, 173f };
        var box = new List<double[]> { new[] { 0.0, 0.0 }, new[] { 0.2, 0.3 }, new[] { 0.1, 0.1 } };
        static List<string> Say(float[]? ok, float vz) =>
            Release.Parts(new Spot { How = "jumpthrow", Vel = new[] { 0f, 0f, 280f }, VzOk = ok }, vz, -31f, null);
        return Of(null, day.Take(2).ToList()) == null && Of(null, day) is [125f, 186f] && Of(new[] { 130f, 190f }, day) is [125f, 190f]
            && Of(new[] { 120f, 150f }, null) is [120f, 150f]
            && Say(null, 147f).Count == 1 && new[] { 147f, 139f, 137f }.All(v => Say(Of(null, day), v).Count == 0)
            && Say(Of(null, day), 90f).Count == 1
            && Fix(box, new[] { 0.15f, 0.38f }) == "height OK · 0.1° more RIGHT" && Fix(box, new[] { 0.1f, 0.2f }) == null
            && Fix(box.Take(2).ToList(), new[] { 0.15f, 0.38f }) == null;
    }
}

public sealed partial class NadeDrill
{
    readonly Dictionary<string, List<float>> _upLand = new();   // a lineup's landed throws' speed up this session

    void UpAdd(string label, bool landed, double? vz)
    {
        if (landed && vz >= UpRange.Jumped) Get(_upLand, label).Add((float)vz);
        StandAdd(label, landed, vz);   // StandFix.cs
    }

    /// <summary>At the release (Release.cs ReleaseAt): the range this throw's jump is judged by.</summary>
    void UpJudge(Spot s)
    {
        if (s.Jumps) s.VzOk = UpRange.Of(s.VzOk, _upLand.GetValueOrDefault(s.Label));
    }

    /// <summary>The row's fields (Bias.cs Aimed, after Fragiled); a landed throw joins the range for the next one.</summary>
    void Upped(Dictionary<string, object?> row, bool landed, Spot s)
    {
        row["vz_ok"] = s.Jumps ? s.VzOk?.Select(v => Math.Round(v)).ToArray() : null;
        (row["vz_fix"], row["vz_rule_ok"]) = (null, UpRange.RuleOk());
        (row["how_fixed"], row["stand_rule_ok"]) = (s.HowFixed, StandFix.RuleOk());   // StandFix.cs: as this throw was judged
        UpAdd(s.Label, landed, row["vz"] as double?);
        if (landed || !_bounced || !s.Jumps || _jumpMs is not { } ms || MathF.Abs(ms) <= Release.LateMs
            || s.VzOk is not { Length: 2 } ok || _aim is not { } a) return;
        _d.Console($"{s.Label}: up {_vz:0} u/s, your landed {ok[0]:0}-{ok[1]:0}: the jump was fine");
        if (UpRange.Fix(_centAim.GetValueOrDefault(s.Label), a) is { } fix) row["vz_fix"] = _why = fix;   // the result's second sentence (Drift.cs Note)
    }
}
