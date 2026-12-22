// NadeDrill: the learn mark moves to his proven aim when it differs from the book (review 1797862708:
// "T Molotov to Clear Close Mid Corners" landed centred 7 times, hints, fade, blind and a call retest,
// at dpitch/dyaw -7.4/+9.0 within 0.4°, 54 to 57 u off, while the yellow cross and every learn drift
// still went by the book's angle, 11.6° away). Builds on OwnPic.cs's Own() without undoing it: once
// Proven.Min or more of this session's centred landings of a lineup (LandBox.cs's _centAim, the row's
// 0.1°) sit within Proven.Spread of one of them on both axes (the biggest such group, the earliest on a
// tie) and their mean is more than Proven.FarDeg (hypot) from the book, that mean is the lineup's angles
// from then on in this session, as his own picture's are: the exact angles he is put on, the drift
// (Drift.cs), Spot.Why's fix, the yellow cross and every aim error go by it, the book's kept in Book.
// Only while Ang is the book's (no own picture yet). The row that proves it logs "proven": true and its
// "own_ang" (its own aim_ref stays "book": its aims are the book's frame); every row of a lineup moved
// so, or made his own picture, logs "book_ang" (the book's [pitch, yaw], 0.1°; null: Ang is the book's).
// A hot reload gets it back from the proven row (OwnLoad). The HUD budget: nothing new on screen, only
// the cross moves; his console says why. coach.nadeproven mirrors it.
using System.Text.Json;

namespace NadeDrill;

public static class Proven
{
    public const int Min = 5;            // centred landings clustered together
    public const double Spread = 1.0;    // each within this of the group's first, each axis
    public const double FarDeg = 5.0;    // their mean this far from the book (hypot)

    internal static double Wrap(double d) => (d % 360 + 540) % 360 - 180;

    /// <summary>The mean [dpitch, dyaw] of the biggest group (Min or more) of `aims` within Spread of
    /// its first, when more than FarDeg off; null: none.</summary>
    public static double[]? Of(IReadOnlyList<double[]>? aims)
    {
        var all = aims ?? Array.Empty<double[]>();
        var best = all.Select(a => all.Where(b => Math.Abs(b[0] - a[0]) <= Spread && Math.Abs(Wrap(b[1] - a[1])) <= Spread).ToList()).MaxBy(g => g.Count);
        if (best is not { Count: >= Min } g) return null;
        var m = new[] { g.Average(x => x[0]), Wrap(g[0][1] + g.Average(x => Wrap(x[1] - g[0][1]))) };   // yaw: across the wrap
        return Math.Sqrt(m[0] * m[0] + m[1] * m[1]) > FarDeg ? m : null;
    }

    /// <summary>A results.jsonl row that moved its lineup off the book (OwnLoad's): own_pic or proven.</summary>
    public static bool Moved(JsonElement r) =>
        new[] { "own_pic", "proven" }.Any(k => r.TryGetProperty(k, out var o) && o.ValueKind == JsonValueKind.True);
}

public sealed partial class NadeDrill
{
    /// <summary>Aimed's, after Owned: the row's "proven" and "book_ang"; the lineup moves to his proven aim.</summary>
    void Proved(Dictionary<string, object?> row, Spot s)
    {
        row["proven"] = false;
        if (s is { Book: null, Ang: { Length: 2 } a } && Proven.Of(_centAim.GetValueOrDefault(s.Label)) is { } m)
        {
            var own = new[] { (float)(a[0] + m[0]), (float)Proven.Wrap(a[1] + m[1]) };
            Own(s, own);
            (row["proven"], row["own_ang"]) = (true, own.Select(c => Math.Round(c, 1)).ToArray());
            _d.Console($"{s.Label}: {Proven.Min}+ centred landings at {m[0]:0.0}° pitch, {m[1]:0.0}° yaw off the book: the yellow cross is there from now on");
        }
        row["book_ang"] = s.Book?.Select(c => Math.Round(c, 1)).ToArray();
    }
}
