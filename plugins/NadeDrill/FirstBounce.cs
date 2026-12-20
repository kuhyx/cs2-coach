// NadeDrill: where a throw first touched the ground (review 1797771266: his HE landings 90-117 u off
// came from pitch errors 9.3° high to 10.7° low, and the burst, after the roll and the fuse, could
// not tell him whether his throw was right). Every throw's row has "first_bounce", the projectile's
// first contact (Bounce.cs, every nade type, null when it never touched or was never thrown), and "first_bounce_off",
// that contact's signed distance from the book's first bounce along the throw (from his release to
// the target, + long, - short; null without a book first bounce). On the landing view an orange line
// goes from the first bounce to the burst. On a hegrenade spot whose book has a first bounce
// (coach.nadedrill book_spot, set by nadecal from the exact-angles throw) the result's second line
// says "first bounce 140 u short" in place of the drift or the why (Note, Drift.cs): one sentence,
// none added. bounce_at keeps meaning where a bounced throw hit the wall (Bounce.cs).
using System.Drawing;
using System.Text.Json.Serialization;
using Vector3 = System.Numerics.Vector3;
using DrillCore;

namespace NadeDrill;

public sealed partial class Spot
{
    /// <summary>The book's first ground contact of this lineup on its exact angles; null: none known.</summary>
    [JsonPropertyName("first_bounce")] public float[]? FirstBounce { get; set; }
}

public static class FirstBounce
{
    /// <summary>`at`'s signed distance from the book's first bounce `book` along the 2D line from
    /// `release` to `target` (+ long, - short); null when that line has no length.</summary>
    public static float? Off(float[] at, float[] book, float[] release, float[] target)
    {
        float dx = target[0] - release[0], dy = target[1] - release[1];
        var len = MathF.Sqrt(dx * dx + dy * dy);
        return len < 1f ? null : ((at[0] - book[0]) * dx + (at[1] - book[1]) * dy) / len;
    }

    /// <summary>The HUD's words for an offset: "first bounce 140 u short".</summary>
    public static string Text(float off) => $"first bounce {MathF.Abs(off):0} u {(off < 0 ? "short" : "long")}";
}

public sealed partial class NadeDrill
{
    string? _firstText;   // on a hegrenade spot with a book first bounce: the result's second line

    /// <summary>The row's first_bounce (the first contact, rounded to 0.1) and first_bounce_off, from
    /// the throw's spot `s` (not Current: Record has moved on when the spot is done); sets _firstText.</summary>
    void FirstBounced(Dictionary<string, object?> row, Spot s)
    {
        var first = row.GetValueOrDefault("how") as string == "stuck" ? null : _bounceAt;   // a stuck one: never thrown
        float? off = first is { } at && s.FirstBounce is { Length: 3 } b && _releasePos is { } r
            && FirstBounce.Off(at, b, r, s.Land) is { } o ? MathF.Round(o, 1) : null;
        row["first_bounce"] = first?.Select(c => MathF.Round(c, 1)).ToArray();
        row["first_bounce_off"] = off;
        _firstText = s.Nade == "hegrenade" && off is { } f ? FirstBounce.Text(f) : null;
    }

    /// <summary>The landing view: an orange line from the first bounce to the burst at `at`, a cross on the bounce.</summary>
    void FirstBounceMark(Vector3 at)
    {
        if (_bounceAt is not { } b) return;
        var p = new Vector3(b[0], b[1], b[2]);
        Marks.Line(p, at, Color.Orange, 2f);
        Marks.Cross(p, Color.Orange, 12f);
    }
}
