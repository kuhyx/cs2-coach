// NadeDrill: the same wrong aim twice (review 1798454969: Window's throws 54 and 59 were aimed within
// 0.7° of each other, 7.2° and 7.3° left of the lineup, but they burst 880 u apart, so SameMiss.cs, which
// compares bursts, said nothing, and Refind.cs would not arm on a height error of 2.2°). Every blind miss
// Refind.cs counts, first throws too, keeps its release aim per lineup until a blind throw of it lands.
// A new one within SameAim.Within of a kept one on both axes and SameAim.Off or more (hypot) off the
// lineup arms the refind whatever the height error, and the result's second sentence is its bigger axis'
// fix, "Same wrong spot: 7° RIGHT", in place of the normal one. The row's "same_aim" says so.
// coach.nadesameaim mirrors it.
using System.Globalization;

namespace NadeDrill;

public static class SameAim
{
    public const double Within = 1.0;   // degrees, each axis: the same aim
    public const double Off = 3.0;      // degrees (hypot) off the lineup: a wrong one

    /// <summary>`aim` ([dpitch, dyaw]) is a wrong one he has released at before.</summary>
    public static bool Same(IReadOnlyList<double[]> earlier, double[] aim) =>
        Math.Sqrt(aim[0] * aim[0] + aim[1] * aim[1]) >= Off - 1e-9
        && earlier.Any(e => Math.Abs(e[0] - aim[0]) <= Within + 1e-9 && Math.Abs(Proven.Wrap(e[1] - aim[1])) <= Within + 1e-9);

    /// <summary>The side the refind turns to (Refind.Side's sign): his yaw's, left when there is none.</summary>
    public static int Side(double[] aim) => aim[1] < 0 ? -1 : 1;

    /// <summary>"Same wrong spot: 7° RIGHT": where to move, on the bigger axis (pitch + is down, yaw + is left).</summary>
    public static string Text(double[] aim)
    {
        var yaw = Math.Abs(aim[1]) >= Math.Abs(aim[0]);
        var v = aim[yaw ? 1 : 0];
        var word = yaw ? (v > 0 ? "RIGHT" : "LEFT") : (v > 0 ? "HIGHER" : "LOWER");
        return $"Same wrong spot: {Math.Abs(v).ToString("0", CultureInfo.InvariantCulture)}° {word}";
    }
}

public sealed partial class NadeDrill
{
    readonly Dictionary<string, List<double[]>> _blindMiss = new();   // label -> its blind misses' aims since its last blind land
    string? _sameAim;   // this throw's "Same wrong spot" line (null: none)

    /// <summary>One counted blind throw's word on its lineup's side (Refind.cs; null: as it was).</summary>
    int? BlindStep(string label, string? level, bool landed, double[]? aim, out bool same)
    {
        same = false;
        if (landed) _blindMiss.Remove(label);
        else if (aim != null)
        {
            var kept = Get(_blindMiss, label);   // SameMiss.cs
            same = SameAim.Same(kept, aim);
            kept.Add(aim);
            if (same) return SameAim.Side(aim);
        }
        return Refind.Step(level, landed, aim?[0], aim?[1]);
    }
}
