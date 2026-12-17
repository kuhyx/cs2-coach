// A flat picture hung in the air in front of the player's view, drawn with Marks (beams):
// for a result that should read at a glance, big, instead of center text (the HUD font
// cannot be made bigger: PrintToCenterHtml shows only an empty box in current CS2).
//
// Board coordinates: x to the right, y up, in world units on a plane `Dist` ahead of the
// eye, square to the view; (0, 0) is where the crosshair points. At 40 units, 1 unit is
// about 1.4 degrees of his view.
using System.Drawing;
using System.Numerics;

namespace DrillCore;

public readonly record struct Board(Vector3 Eye, float Pitch, float Yaw, float Dist = 40f)
{
    /// <summary>The world point at board (x, y).</summary>
    public Vector3 At(float x, float y)
    {
        float p = Pitch * MathF.PI / 180, w = Yaw * MathF.PI / 180;
        var fwd = new Vector3(MathF.Cos(p) * MathF.Cos(w), MathF.Cos(p) * MathF.Sin(w), -MathF.Sin(p));
        var right = new Vector3(MathF.Sin(w), -MathF.Cos(w), 0);
        var up = Vector3.Cross(right, fwd);
        return Eye + fwd * Dist + right * x + up * y;
    }

    public void Line(float x1, float y1, float x2, float y2, Color c, float width = 0.3f) =>
        Marks.Line(At(x1, y1), At(x2, y2), c, width);

    /// <summary>A circle of n segments; dashed draws every other one.</summary>
    public void Circle(float cx, float cy, float r, Color c, float width = 0.3f, int n = 16, bool dashed = false)
    {
        for (var i = 0; i < n; i += dashed ? 2 : 1)
        {
            float a = i * 2 * MathF.PI / n, b = (i + 1) * 2 * MathF.PI / n;
            Line(cx + r * MathF.Cos(a), cy + r * MathF.Sin(a), cx + r * MathF.Cos(b), cy + r * MathF.Sin(b), c, width);
        }
    }

    /// <summary>An arrow from (x1, y1) to (x2, y2), its head at the end.</summary>
    public void Arrow(float x1, float y1, float x2, float y2, Color c, float width = 0.4f, float head = 1.2f)
    {
        Line(x1, y1, x2, y2, c, width);
        var a = MathF.Atan2(y2 - y1, x2 - x1);
        foreach (var turn in new[] { 2.6f, -2.6f })
            Line(x2, y2, x2 + head * MathF.Cos(a + turn), y2 + head * MathF.Sin(a + turn), c, width);
    }

    /// <summary>A rectangle's outline from (x1, y1) to (x2, y2).</summary>
    public void Frame(float x1, float y1, float x2, float y2, Color c, float width = 0.25f)
    {
        Line(x1, y1, x2, y1, c, width);
        Line(x2, y1, x2, y2, c, width);
        Line(x2, y2, x1, y2, c, width);
        Line(x1, y2, x1, y1, c, width);
    }
}
