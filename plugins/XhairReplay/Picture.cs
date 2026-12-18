// What went wrong in a rep, as a picture with no words (kuhy, 2026-12-17: the result text was
// far too small, "should not be shown as text but full graphical"). XhairReplay hangs it on a
// Board in front of his view for the pause after each rep, about a third of the screen wide.
//
// One scale for all of it, as he saw it at the bot's distance when crosshair height was judged
// (every part in the same units at that distance, so in his view's degrees; the wider side of the
// band is BandU board units from the head, kuhy 2026-12-18: "feels like bullshit and not where I
// hold it at all", the band was a flat 12 units at any range):
//   - the bot: a green head (the target) on silver shoulders and body;
//   - the band his crosshair must be in (Aim.Band: wider at range, a sniper's reaching down the
//     body): two bright green lines, the zone between them hatched;
//   - his crosshair where it was then: green when height and side were kept, red when not;
//     past the edge of the board it sits on the edge;
//   - a yellow arrow from it to the head: the way to move it;
//   - a dashed blue ring around the head: how far off his crosshair was in the match (inside
//     the ring: better than the match);
//   - top left, and the frame's colour: a tick, green when won with every hit on the head,
//     yellow when won otherwise, orange for a spray kill ("won_spray": no win); a red cross
//     when lost or height or angle failed; a yellow clock on a time out, a red one when he was
//     on the head and did not shoot ("slow").
using System.Drawing;
using DrillCore;

namespace XhairReplay;

public static class Picture
{
    const float W = 14f, H = 10f;    // half width and half height of the board
    const float HeadR = Aim.HeadR;   // a head's radius, world units
    const float Shoulders = 8f;      // shoulders below the head's middle, world units
    const float ShoulderW = 9f;      // half the shoulders' width, world units
    const float BandU = 6f;          // the band's wider side: board units from the head
    const float Arm = 1.5f, Gap = 0.5f;  // the crosshair's arms
    static readonly Color BandColor = Color.FromArgb(0, 230, 0), Hatch = Color.FromArgb(0, 150, 0);

    /// <summary>Board units per world unit at the bot: the band's wider side BandU from the head
    /// (no band: as a 12-unit one).</summary>
    public static float Scale((float Lo, float Hi)? band) =>
        BandU / (band is { } b && Math.Max(b.Hi, -b.Lo) > 0 ? Math.Max(b.Hi, -b.Lo) : 12f);

    /// <param name="height">crosshair above (+) or below (-) his head, units; null: not judged</param>
    /// <param name="sideU">crosshair right (+) or left (-) of his head, units at his distance</param>
    /// <param name="ground">his distance along the ground then, units (for the match ring)</param>
    /// <param name="band">the height band he was judged by (units under, over the head); null: none</param>
    /// <param name="ok">height and side kept</param>
    public static void Draw(Board b, string result, bool clean, float? height, float? sideU,
        float? ground, float matchDeg, (float Lo, float Hi)? band, bool ok)
    {
        var s = Scale(band);
        var outcome = result == "won" ? clean ? Color.Lime : Color.Yellow
            : result == "won_spray" ? Color.Orange
            : result.StartsWith("timeout") ? Color.Yellow : Color.Red;
        b.Frame(-W, -H, W, H, outcome, 0.5f);
        Icon(b, result, outcome, -W + 2.5f, H - 2.5f);

        if (band is { } bd)
        {
            float top = Math.Min(bd.Hi * s, H - 0.5f), bottom = Math.Max(bd.Lo * s, -H + 0.5f);
            for (var y = bottom + 1f; y < top - 0.5f; y += 1f)
                b.Line(-W + 4.5f, y, W - 0.5f, y, Hatch, 0.08f);
            foreach (var y in new[] { top, bottom })
                b.Line(-W + 0.5f, y, W - 0.5f, y, BandColor, 0.3f);
        }

        var r = HeadR * s;
        float sy = -Shoulders * s, sx = ShoulderW * s;
        b.Line(0, -r, 0, sy, Color.Silver, 0.4f);
        b.Line(-sx, sy, sx, sy, Color.Silver, 0.4f);
        b.Line(-sx, sy, -sx * 0.8f, -H, Color.Silver, 0.4f);
        b.Line(sx, sy, sx * 0.8f, -H, Color.Silver, 0.4f);
        b.Circle(0, 0, r, Color.Lime, 0.35f);

        if (ground is { } g && matchDeg > 0)
        {
            var ring = g * MathF.Tan(matchDeg * MathF.PI / 180) * s;
            if (ring > r + 0.3f && ring < H - 0.5f) b.Circle(0, 0, ring, Color.DeepSkyBlue, 0.2f, 24, dashed: true);
        }

        if (height is not { } h) return;
        var cx = Math.Clamp((sideU ?? 0) * s, -W + 2f, W - 2f);
        var cy = Math.Clamp(h * s, -H + 2f, H - 2f);
        var c = ok ? Color.Lime : Color.Red;
        b.Line(cx - Gap - Arm, cy, cx - Gap, cy, c, 0.5f);
        b.Line(cx + Gap, cy, cx + Gap + Arm, cy, c, 0.5f);
        b.Line(cx, cy - Gap - Arm, cx, cy - Gap, c, 0.5f);
        b.Line(cx, cy + Gap, cx, cy + Gap + Arm, c, 0.5f);

        var d = MathF.Sqrt(cx * cx + cy * cy);
        const float start = Gap + Arm + 0.4f;
        if (ok || d - start - r - 0.4f < 0.8f) return;
        float ux = cx / d, uy = cy / d;  // from the head toward his crosshair
        b.Arrow(cx - ux * start, cy - uy * start, ux * (r + 0.4f), uy * (r + 0.4f), Color.Yellow, 0.45f);
    }

    static void Icon(Board b, string result, Color c, float x, float y)
    {
        const float w = 0.55f;
        if (result.StartsWith("won"))
        {
            b.Line(x - 1.3f, y, x - 0.3f, y - 1.1f, c, w);
            b.Line(x - 0.3f, y - 1.1f, x + 1.4f, y + 1.3f, c, w);
        }
        else if (result.StartsWith("timeout") || result == "slow")  // red when on his head with no shot
        {
            b.Circle(x, y, 1.3f, c, 0.35f, 12);
            b.Line(x, y, x, y + 0.9f, c, 0.35f);
            b.Line(x, y, x + 0.7f, y, c, 0.35f);
        }
        else
        {
            b.Line(x - 1.2f, y - 1.2f, x + 1.2f, y + 1.2f, c, w);
            b.Line(x - 1.2f, y + 1.2f, x + 1.2f, y - 1.2f, c, w);
        }
    }
}
