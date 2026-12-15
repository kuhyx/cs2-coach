// Marks a drill draws in the world for the player to see: coloured lines (beams) that stay
// until the drill clears them, e.g. where his crosshair was and where the head was.
using System.Drawing;
using System.Numerics;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API;

namespace DrillCore;

public static class Marks
{
    static readonly List<CBeam> Beams = new();

    /// <summary>A line from a to b.</summary>
    public static void Line(Vector3 a, Vector3 b, Color c, float width = 0.6f)
    {
        var beam = Utilities.CreateEntityByName<CBeam>("beam");
        if (beam == null) return;
        beam.Render = c;
        beam.Width = width;
        beam.EndWidth = width;
        beam.Teleport(a, Vector3.Zero, Vector3.Zero);
        beam.EndPos.X = b.X;
        beam.EndPos.Y = b.Y;
        beam.EndPos.Z = b.Z;
        beam.DispatchSpawn();
        Beams.Add(beam);
    }

    /// <summary>A small 3D cross at p.</summary>
    public static void Cross(Vector3 p, Color c, float size = 3f)
    {
        Line(p - new Vector3(size, 0, 0), p + new Vector3(size, 0, 0), c);
        Line(p - new Vector3(0, size, 0), p + new Vector3(0, size, 0), c);
        Line(p - new Vector3(0, 0, size), p + new Vector3(0, 0, size), c);
    }

    public static void Clear()
    {
        foreach (var b in Beams)
            if (b.IsValid) b.Remove();
        Beams.Clear();
    }
}
