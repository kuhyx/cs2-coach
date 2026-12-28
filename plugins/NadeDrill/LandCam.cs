// NadeDrill: where the landing view stands (review 1798457114). Seen in its demo: after the burst the pawn
// fell, 41 of 72 landings, up to 260 u in 1 s (MOVETYPE_NONE does not hold it in the air), so the landing slid
// out of the middle of the view (f01 A Long, f10 Banana); at Church the eye was in a wall (f12). And the white
// flight line and the first-bounce line ran from the landing right past the eye. So: Pick() tries eyes round
// the landing, each cut Short of the first solid on the line from the landing: 30, 45 and 90 deg to each side
// of the flight, straight above, then the same sides low (under a roof). The first with Good u (out of the
// smoke) and OffLine deg off the lines, else with Min u, else the one farthest off them, else the longest there
// is: some eye always sees the landing. The white line is judged in the picture each eye would have, all of it: a
// smoke that came back off a wall by Banana flew across the 30 deg eye's view, its line ending 31 deg to the side.
// NadeDrill.CamHold.cs traces for it and holds the pawn there.
using System.Numerics;

namespace NadeDrill;

/// <summary>An eye by the landing: where, how far, degrees to the side of the flight (null: above), under a roof.</summary>
public readonly record struct LandEye(Vector3 Eye, float U, float? Side, bool Low);

public static class LandCam
{
    public const float Back = 260f, Up = 180f, LowUp = 60f;
    public const float Short = 16f;      // the eye this far before a wall
    public const float Min = 120f, Good = 200f;
    public const float OffLine = 20f;    // degrees between the eye and a drawn line, seen from the landing
    static readonly float[] Sides = { 30f, -30f, 45f, -45f, 90f, -90f };

    /// <summary>The eyes tried round a landing reached along `dir` (flat, length 1), best first, as offsets.</summary>
    public static IEnumerable<(Vector3 Off, float? Side, bool Low)> Tries(Vector3 dir)
    {
        foreach (var s in Sides) yield return (Offset(dir, s, Up), s, false);
        yield return (-dir + new Vector3(0, 0, Back), null, false);   // a hair behind: the view keeps its yaw
        foreach (var s in Sides) yield return (Offset(dir, s, LowUp), s, true);
    }

    static Vector3 Offset(Vector3 dir, float side, float up)
    {
        var (sin, cos) = MathF.SinCos(side * MathF.PI / 180f);
        return new Vector3(-(dir.X * cos - dir.Y * sin) * Back, -(dir.X * sin + dir.Y * cos) * Back, up);
    }

    /// <summary>The eye for a landing at `at`: `lines` are where the drawn lines go from it, `line(eye)` how near the
    /// middle of that eye's picture the white one comes (degrees), `free(a, b)` how far from a towards b nothing
    /// solid is in the way (b's distance: all of it).</summary>
    public static LandEye Pick(Vector3 at, Vector3 dir, IReadOnlyList<Vector3> lines, Func<Vector3, float> line, Func<Vector3, Vector3, float> free)
    {
        var all = new List<(LandEye E, float Off)>();
        foreach (var (off, side, low) in Tries(dir))
        {
            var len = off.Length();
            var hit = MathF.Min(len, free(at, at + off));
            var u = hit >= len ? len : hit - MathF.Min(Short, hit / 2f);   // a wall at his nose: half way
            var eye = at + off / len * u;
            all.Add((new LandEye(eye, u, side, low), lines.Select(l => Apart(off, l - at)).Append(line(eye)).Min()));
        }
        foreach (var min in new[] { Good, Min })
            foreach (var (e, off) in all)
                if (e.U >= min && off >= OffLine) return e;
        var far = all.Where(x => x.E.U >= Min).ToList();
        return far.Count > 0 ? far.MaxBy(x => x.Off).E : all.MaxBy(x => x.E.U).E;
    }

    /// <summary>How near the middle of the picture (eye at `eye`, looking at `at`) the line `segs` comes, in
    /// degrees; null: no line left.</summary>
    public static float? OffCentre(Vector3 eye, Vector3 at, IEnumerable<(Vector3 A, Vector3 B)> segs)
    {
        float? min = null;
        foreach (var (a, b) in segs)
            foreach (var p in new[] { a, (a + b) / 2f, b })
                if (Apart(at - eye, p - eye) is var d && !(d >= min)) min = d;
        return min;
    }

    static float Apart(Vector3 a, Vector3 b)
    {
        var l = a.Length() * b.Length();
        return l < 1f ? 180f : MathF.Acos(Math.Clamp(Vector3.Dot(a, b) / l, -1f, 1f)) * 180f / MathF.PI;
    }
}
