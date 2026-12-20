// A placement rep also for a spot he misses sideways (idea 1797771641-3; review 1797771641: spot 22
// went 0 for 5, always left, side_off -3.1, -6.8, -6.0, -6.2, -10.6 degrees, off_deg 12.6, 11.1 and
// 14.8 on its height fails, yet its height miss averaged 13.9 u, under 2 x its 15.7 u band, so the
// height rule of Place.cs never fired). Next to the heights, a spot keeps its last Last measured
// side errors (any rep that logged side_off) and degrees off at first sight (off_deg, not on a rep he
// had in view from its start: the gate's median skips those too). It is stuck as well when the side
// errors all lie over SideDeg the same way, or the degrees average over OffDeg (2 x the gate's 3).
// A place rep's own are not counted, a test lap's neither, and the mode's end clears them.
// coach.xhairplace replays it.
namespace XhairReplay;

public static class PlaceSide
{
    public const int Last = 4;
    public const float SideDeg = 3f, OffDeg = 6f;

    /// <summary>The last Last side errors all over SideDeg one way (+ left of his head, as Aim.SideOff).</summary>
    public static bool Leans(IReadOnlyList<float> side) =>
        side.Count >= Last && (side.All(x => x > SideDeg) || side.All(x => x < -SideDeg));

    /// <summary>The last Last degrees off at first sight average over OffDeg (to 0.01, as coach.xhairplace).</summary>
    public static bool Wide(IReadOnlyList<float> deg) => deg.Count >= Last && Math.Round(deg.Average(), 2) > OffDeg;

    /// <summary>Adds a measure (null: none) and keeps the last Last.</summary>
    public static void Add(List<float> to, float? x)
    {
        if (x is not { } v) return;
        to.Add(v);
        if (to.Count > Last) to.RemoveAt(0);
    }

    /// <summary>The side bias of the last side errors, as "6.5° LEFT" ("" while none or under SideDeg).</summary>
    public static string Bias(IReadOnlyList<float> side)
    {
        if (side.Count == 0 || side.Average() is var m && Math.Abs(m) <= SideDeg) return "";
        return $"{Math.Abs(m):0.0}° {(m > 0 ? "LEFT" : "RIGHT")}";
    }
}
