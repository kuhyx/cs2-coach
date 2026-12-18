// Marks a drill draws in the world for the player to see: coloured lines (beams) that stay
// until the drill clears them, e.g. where his crosshair was and where the head was.
//
// Only players see them, never GOTV (OffTv): with the spray drill's 30+ beams in the demo,
// demoparser2 lost its place in the entity stream (EntityNotFound from the first rep on, so
// the session's demo could not be read at all; kuhy's spray drill, 2026-12-15).
using System.Drawing;
using System.Numerics;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API;

namespace DrillCore;

public static class Marks
{
    static readonly List<CBeam> Beams = new();

    /// <summary>A line from a to b (its beam, to take it away alone: Remove).</summary>
    public static CBeam? Line(Vector3 a, Vector3 b, Color c, float width = 0.6f)
    {
        var beam = Utilities.CreateEntityByName<CBeam>("beam");
        if (beam == null) return null;
        beam.Render = c;
        beam.Width = width;
        beam.EndWidth = width;
        beam.Teleport(a, Vector3.Zero, Vector3.Zero);
        beam.EndPos.X = b.X;
        beam.EndPos.Y = b.Y;
        beam.EndPos.Z = b.Z;
        beam.DispatchSpawn();
        Beams.Add(beam);
        return beam;
    }

    /// <summary>Take these lines away, the rest stay.</summary>
    public static void Remove(IEnumerable<CBeam> beams)
    {
        foreach (var b in beams)
        {
            if (b.IsValid) b.Remove();
            Beams.Remove(b);
        }
    }

    /// <summary>A small 3D cross at p.</summary>
    public static void Cross(Vector3 p, Color c, float size = 3f)
    {
        Line(p - new Vector3(size, 0, 0), p + new Vector3(size, 0, 0), c);
        Line(p - new Vector3(0, size, 0), p + new Vector3(0, size, 0), c);
        Line(p - new Vector3(0, 0, size), p + new Vector3(0, 0, size), c);
    }

    /// <summary>A circle of radius r around p facing along `normal` (an aim mark facing the eye).</summary>
    public static void Circle(Vector3 p, Vector3 normal, float r, Color c, int n = 16, float width = 0.8f)
    {
        var f = Vector3.Normalize(normal);
        var u = Vector3.Normalize(Vector3.Cross(f, MathF.Abs(f.Z) > 0.9f ? Vector3.UnitX : Vector3.UnitZ));
        var v = Vector3.Cross(f, u);
        for (var i = 0; i < n; i++)
        {
            float a0 = MathF.Tau * i / n, a1 = MathF.Tau * (i + 1) / n;
            Line(p + r * (MathF.Cos(a0) * u + MathF.Sin(a0) * v), p + r * (MathF.Cos(a1) * u + MathF.Sin(a1) * v), c, width);
        }
    }

    /// <summary>A flat ring of radius r around p (a nade drill's stand spot or landing zone).</summary>
    public static void Ring(Vector3 p, float r, Color c, int n = 24, float width = 0.8f)
    {
        for (var i = 0; i < n; i++)
        {
            float a0 = MathF.Tau * i / n, a1 = MathF.Tau * (i + 1) / n;
            Line(p + new Vector3(r * MathF.Cos(a0), r * MathF.Sin(a0), 2), p + new Vector3(r * MathF.Cos(a1), r * MathF.Sin(a1), 2), c, width);
        }
    }

    /// <summary>CheckTransmit listener (Drill.Load registers it): the beams are not sent to
    /// GOTV (the HLTV client, or a slot with no player), so the drill's demo stays readable.</summary>
    public static void OffTv(CCheckTransmitInfoList infos)
    {
        var text = ScreenText.Entity;
        if (Beams.Count == 0 && text == null) return;
        foreach (var (info, player) in infos)
        {
            if (player != null && !player.IsHLTV) continue;
            if (text != null)
            {
                info.TransmitEntities.Remove(text);
                info.TransmitAlways.Remove(text);
            }
            foreach (var b in Beams)
                if (b.IsValid)
                {
                    info.TransmitEntities.Remove(b);
                    info.TransmitAlways.Remove(b);
                }
        }
    }

    /// <summary>Every plugin also calls it in Unload: after a hot reload (e2e.py --deploy) the
    /// new build cannot see the old one's beams, so they would hang there and reach GOTV.</summary>
    public static void Clear()
    {
        foreach (var b in Beams)
            if (b.IsValid) b.Remove();
        Beams.Clear();
    }
}
