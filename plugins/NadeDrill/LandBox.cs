// NadeDrill: a miss's fix from his own landed aim (review 1797759620: Jungle missed 3 times, 289 u
// off, and each time the HUD said "aim 4° HIGHER, 1° more LEFT", the book angle's fix. His height
// (3.7 to 3.9° below the book angle) sat inside his landed range (2.5 to 7.3° below); only his side
// (1.0 to 1.1° right) was outside his landed one (up to 0.9° right), and the SAME MISS line said
// "0.2° more LEFT": the two lines disagreed). Once the lineup has LandBox.Min or more landed throws
// this session (SameMiss.cs's _landAim), a miss's why names its aim by the box of those landed aims
// (their [dpitch, dyaw] ranges) in place of the book angle's: an axis inside the box says "height OK"
// or "side OK", one outside says its distance to the box's edge, "height OK · 0.2° more LEFT". Fewer
// landed throws: the book angle's fix, "aim 4° HIGHER, 1° more LEFT" (Spot.Why). Same line, same
// place on the HUD (the HUD budget: no new line). coach.nadebox mirrors it for the review's checks.
using System.Globalization;

namespace NadeDrill;

public static class LandBox
{
    public const int Min = 5;       // landed throws of the lineup before his range stands in for the book angle
    public const double Hair = 0.05; // degrees past the box's edge that count (under it: inside)
    static readonly CultureInfo Inv = CultureInfo.InvariantCulture;

    /// <summary>The book angle's fix from his dpitch and dyaw (pitch + is down, yaw + is left): "aim 44° HIGHER, 10° more RIGHT"; null within half a degree.</summary>
    public static string? Book(float dp, float dy)
    {
        var aim = new List<string>();
        if (MathF.Abs(dp) > 0.5f) aim.Add($"{MathF.Abs(dp):0}° {(dp > 0 ? "HIGHER" : "LOWER")}");
        if (MathF.Abs(dy) > 0.5f) aim.Add($"{MathF.Abs(dy):0}° more {(dy > 0 ? "RIGHT" : "LEFT")}");
        return aim.Count > 0 ? "aim " + string.Join(", ", aim) : null;
    }

    /// <summary>"height OK · 0.2° more LEFT": `aim` ([dpitch, dyaw] at the release) against the box of
    /// `landed`; null with fewer than Min landed (or no aim).</summary>
    public static string? Fix(IReadOnlyList<double[]>? landed, double[]? aim)
    {
        if (landed is not { Count: >= Min } || aim == null) return null;
        return Axis(landed, aim, 0) + " · " + Axis(landed, aim, 1);
    }

    static string Axis(IReadOnlyList<double[]> landed, double[] aim, int k)
    {
        double lo = landed.Min(a => a[k]), hi = landed.Max(a => a[k]), v = aim[k];
        var o = v > hi ? v - hi : v < lo ? v - lo : 0;   // + : past the top of the box
        if (Math.Abs(o) < Hair) return k == 0 ? "height OK" : "side OK";
        var word = k == 0 ? (o > 0 ? "HIGHER" : "LOWER") : (o > 0 ? "more RIGHT" : "more LEFT");
        return $"{Math.Abs(o).ToString("0.0", Inv)}° {word}";
    }
}

public sealed partial class NadeDrill
{
    /// <summary>This throw's box fix (LandBox.Fix) over its lineup's landed aims so far; null: book angle's.</summary>
    string? BoxFix(Spot s, float[]? aim) =>
        aim == null ? null : LandBox.Fix(_landAim.GetValueOrDefault(s.Label), new[] { Math.Round(aim[0], 1), Math.Round(aim[1], 1) });   // the row's, rounded to 0.1 (SameMiss.cs)
}
