// NadeDrill: the learn mark moves to his proven aim when it differs from the book (review 1797862708:
// "T Molotov to Clear Close Mid Corners" landed centred 7 times, hints, fade, blind and a call retest,
// at dpitch/dyaw -7.4/+9.0 within 0.4°, 54 to 57 u off, while the yellow cross and every learn drift
// still went by the book's angle, 11.6° away). Builds on OwnPic.cs's Own() without undoing it: once
// Proven.Min or more of this session's centred landings of a lineup (LandBox.cs's _centAim, the row's
// 0.1°) sit within Proven.Spread of one of them on both axes (the biggest such group, the earliest on a
// tie) and their mean is more than Proven.FarDeg (hypot) from the book, that mean is the lineup's angles
// from then on in this session, as his own picture's are: the exact angles he is put on, the drift
// (Drift.cs), Spot.Why's fix, the yellow cross and every aim error go by it, the book's kept in Book.
// Only landings he aimed himself with an upright body count, none from the exact angles, and a knife-edge
// lineup moves to its safer aim the same way (KnifeBack.cs, why there). Only while Ang is the book's (no own
// picture yet). The row that proves it logs "proven": true and its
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

    /// <summary>The mean [dpitch, dyaw] of the biggest group (`least` or more) of `all` within `spread` of
    /// its first, when more than `far` off; null: none. KnifeBack.cs asks it for a safer aim with its own limits.</summary>
    public static double[]? Of(IReadOnlyList<double[]> all, int least = Min, double spread = Spread, double far = FarDeg)
    {
        var best = all.Select(a => all.Where(b => Math.Abs(b[0] - a[0]) <= spread && Math.Abs(Wrap(b[1] - a[1])) <= spread).ToList()).MaxBy(g => g.Count);
        if (best is not { } g || g.Count < least) return null;
        var m = new[] { g.Average(x => x[0]), Wrap(g[0][1] + g.Average(x => Wrap(x[1] - g[0][1]))) };   // yaw: across the wrap
        return Math.Sqrt(m[0] * m[0] + m[1] * m[1]) > far ? m : null;
    }

    /// <summary>A results.jsonl row that moved its lineup off the book (OwnLoad's): own_pic or proven.</summary>
    public static bool Moved(JsonElement r) =>
        new[] { "own_pic", "proven" }.Any(k => r.TryGetProperty(k, out var o) && o.ValueKind == JsonValueKind.True);
}

public sealed partial class NadeDrill
{
    /// <summary>Aimed's, after Owned: the row's "proven" and "book_ang"; the lineup moves to his proven aim,
    /// or a fragile one to its safer aim (KnifeBack.cs, KnifeSplit.cs; the row's "safe_off").</summary>
    void Proved(Dictionary<string, object?> row, Spot s)
    {
        row["proven"] = false;
        var log = KnifeBacked(row, s);
        if (s is { Book: null, Ang: { Length: 2 } } && (log.Far() ?? log.Safer() ?? log.Split()) is { } m)
        {
            var safer = log.Far() == null;
            if (safer) s.SafeOff = m.Select(c => Math.Round(c, 2)).ToArray();
            (row["proven"], row["own_ang"]) = (true, OwnOff(s, safer ? s.SafeOff! : m).Select(c => Math.Round(c, 1)).ToArray());
            log.Moved();
            _sides = null;   // Refind.cs: his blind misses' aims, read again in the new frame
            row["fragile"] = log.Tagged;
            _d.Console($"{s.Label}: {(safer ? "its landings clear of its misses" : $"{Proven.Min}+ centred landings")} at {m[0]:0.0}° pitch, {m[1]:0.0}° yaw off the book: the yellow cross is there from now on");
        }
        (row["book_ang"], row["safe_off"]) = (s.Book?.Select(c => Math.Round(c, 1)).ToArray(), s.SafeOff);
        BadLineup(row, log, s);   // BadLineup.cs: may leave the lineup
    }
}
