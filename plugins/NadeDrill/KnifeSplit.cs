// NadeDrill: where his landings and misses of a fragile lineup split cleanly, the mark moves off the edge
// (idea 1798456040-2: Apartments Window landed 0.10 to 0.71° below the mark and missed at 0.00° or above,
// or at 0.99° below; Jungle&Connector landed 0.20° above to 0.04° below and bounced 0.12 and 0.14° below).
// Checked after KnifeBack.cs's safer aim and before the lineup is left fragile: SplitLands landings and,
// per axis, SplitMisses misses or bounces within SplitBeside of the landed box on the other axis. A miss
// inside this axis's range but outside the box on the other is that other axis's miss: it says nothing
// here. None of the rest inside the range: the mark goes to its middle (misses on both sides), or to the
// landed end away from them (one side, and only an end SafeMin landings share within SafeSpread, or one stray
// landing would carry the mark: Banana's 0.57°), and only SplitBeside or more clear of every one of them.
// Only throws he aimed himself with his body upright, misses with nothing but the aim in their why.
// coach.nadesplit mirrors it.
using System.Text.Json;
using System.Text.RegularExpressions;

namespace NadeDrill;

public sealed partial class KnifeLog
{
    public const int SplitLands = 4;         // landings, any grade
    public const int SplitMisses = 2;        // misses or bounces beside them
    public const double SplitBeside = 0.2;   // degrees: this near the box on the other axis, this clear of a miss

    static readonly Regex AimOnly = new(@"^(aim \d+(\.\d+)?° (more )?(HIGHER|LOWER|LEFT|RIGHT)|\d+(\.\d+)?° more (LEFT|RIGHT))$");

    readonly List<double[]> _up = new(), _off = new();   // upright: every landing, the plain misses and bounces

    void SplitAdd(JsonElement r, double[] a, string? res)
    {
        if (!Upright(r)) return;
        if (res == "landed") _up.Add(a);
        else if (res is "missed" or "bounced" && Two(r, "stand_off") is { } o && Math.Sqrt(o[0] * o[0] + o[1] * o[1]) <= Knife.Feet
                 && Str(r, "why") is { } why && (why == "" || why.Split(", ").All(p => AimOnly.IsMatch(p)))) _off.Add(a);
    }

    /// <summary>A fragile lineup's mark off the edge, [dpitch, dyaw] off the mark; null: no clean split.</summary>
    public double[]? Split()
    {
        if (!Tagged || _up.Count < SplitLands) return null;
        var to = new double[2];
        for (var k = 0; k < 2; k++)
        {
            var j = 1 - k;
            double lo = _up.Min(a => a[k]), hi = _up.Max(a => a[k]), from = _up.Min(a => a[j]), till = _up.Max(a => a[j]);
            var seen = _off.Where(m => m[j] >= from - SplitBeside - 1e-9 && m[j] <= till + SplitBeside + 1e-9
                                       && !(m[k] >= lo && m[k] <= hi && (m[j] < from || m[j] > till))).ToList();
            if (seen.Count < SplitMisses || seen.Any(m => m[k] >= lo && m[k] <= hi)) continue;
            bool above = seen.Any(m => m[k] > hi), below = seen.Any(m => m[k] < lo);
            var v = above && below ? (lo + hi) / 2 : above ? lo : hi;
            if (above != below && _up.Count(a => Math.Abs(a[k] - v) <= SafeSpread + 1e-9) < SafeMin) continue;   // a lone end: no proof
            if (seen.All(m => Math.Abs(m[k] - v) >= SplitBeside - 1e-9)) to[k] = v;
        }
        return to[0] != 0 || to[1] != 0 ? to : null;
    }

    // Jungle&Connector's throws of session 1798456040, its bounces knife-edge (tests/test_nadesplit.py)
    const string Jungle = """
        {"result":"missed","aim_01":[0,-0.26],"why":""}
        {"result":"landed","grade":"centred","aim_01":[0,0.24]}
        {"result":"landed","grade":"centred","aim_01":[-0.02,0.2]}
        {"result":"landed","grade":"centred","aim_01":[-0.14,0.14]}
        {"result":"landed","grade":"centred","aim_01":[-0.04,0.18]}
        {"result":"bounced","knife_edge":true,"aim_01":[0.12,0.3],"why":""}
        {"result":"landed","grade":"centred","aim_01":[0,0.14]}
        {"result":"landed","grade":"centred","aim_01":[-0.12,0.2]}
        {"result":"landed","grade":"centred","aim_01":[-0.18,0.28]}
        {"result":"landed","grade":"centred","aim_01":[0.04,0.22]}
        {"result":"bounced","knife_edge":true,"aim_01":[0.14,0.24],"why":""}
        """;

    /// <summary>The split replayed: none before the second bounce, then 0.18° higher; not on rows without "body".</summary>
    internal static bool SplitOk()
    {
        var (up, asLogged) = (new KnifeLog(), new KnifeLog());
        var lines = Jungle.Split('\n');
        var early = false;
        for (var i = 0; i < lines.Length; i++)
        {
            var line = lines[i].Replace("\"aim_01\"", "\"stand_off\":[0,0],\"aim_01\"");
            using var tall = JsonDocument.Parse(line.Replace("\"aim_01\"", "\"placed\":{\"body\":0},\"aim_01\""));
            using var bare = JsonDocument.Parse(line);
            up.Add(tall.RootElement);
            asLogged.Add(bare.RootElement);
            early |= i < lines.Length - 1 && up.Split() != null;
        }
        return !early && At(up.Split(), -0.18, 0) && asLogged.Split() == null;
    }

    static bool At(double[]? m, double p, double y) => m != null && Math.Abs(m[0] - p) < 0.001 && Math.Abs(m[1] - y) < 0.001;
}
