// Where his nade burst against his match one (Spot.Land), in his own words: short or long
// along the line from where he threw in the match to that burst, left or right of it, high or
// low (review 1797520807: on spot 1 the retry landed 870 units off and on spot 5 575 off, so
// he guessed instead of correcting). The row's "land_off"; a wasted throw says "340 u short-left".
namespace UtilityDrill;

public sealed record Miss(float Dist, float Long, float Left, float Up)
{
    public const float OnItU = 64f;     // nearer than this: on it
    public const float WordShare = 0.38f;   // a direction is named when at least this share of the distance (22 degrees off its axis)

    /// <summary>His burst `land` against the spot's match burst (null: no burst).</summary>
    public static Miss? Of(Spot s, float[]? land)
    {
        if (land is not { Length: 3 } l || s.Land is not { Length: 3 } m || s.Pos is not { Length: 3 } p) return null;
        float fx = m[0] - p[0], fy = m[1] - p[1];
        var n = MathF.Sqrt(fx * fx + fy * fy);
        if (n < 1f) (fx, fy, n) = (MathF.Cos(s.Ang[1] * MathF.PI / 180f), MathF.Sin(s.Ang[1] * MathF.PI / 180f), 1f);
        (fx, fy) = (fx / n, fy / n);
        float dx = l[0] - m[0], dy = l[1] - m[1], dz = l[2] - m[2];
        return new Miss(MathF.Sqrt(dx * dx + dy * dy + dz * dz), dx * fx + dy * fy, dy * fx - dx * fy, dz);
    }

    /// <summary>"short-left", "long-high"; "on it" when nearer than OnItU.</summary>
    public string Words
    {
        get
        {
            if (Dist < OnItU) return "on it";
            var cut = Dist * WordShare;
            var w = new List<string>();
            if (MathF.Abs(Long) >= cut) w.Add(Long < 0 ? "short" : "long");
            if (MathF.Abs(Left) >= cut) w.Add(Left > 0 ? "left" : "right");
            if (MathF.Abs(Up) >= cut) w.Add(Up > 0 ? "high" : "low");
            return string.Join("-", w);
        }
    }

    /// <summary>"340 u short-left" (of the match burst), or "on it".</summary>
    public string Line => Dist < OnItU ? "on it" : $"{Dist:0} u {Words}";

    public Dictionary<string, object> Row() => new()
    {
        ["u"] = Math.Round(Dist), ["long"] = Math.Round(Long), ["left"] = Math.Round(Left), ["up"] = Math.Round(Up),
    };
}
