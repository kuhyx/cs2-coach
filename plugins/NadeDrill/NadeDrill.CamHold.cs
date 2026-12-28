// NadeDrill: the landing view is chosen, traced and held (review 1798457114; the choice: LandCam.cs).
// The row is written before the view goes there, so CamRow picks the eye and says how it sees:
//   cam_clear  a trace from that eye to the landing meets nothing solid (null: no landing view, no trace)
//   cam_u      how far the eye is from the landing; cam_side: degrees to the side of the flight (null: above)
//   cam_line   how near the middle of that picture the white flight line comes, in degrees (null: none left);
//              its last LineCut u go at the burst, they ran from the landing right at the eye
//   cam_slip   how far the pawn of the landing view before this throw got from its place at the worst:
//              CamHold puts it back every tick (it fell up to 260 u in 1 s), his mouse still turns the view
// coach.nadecam reads them for the review. In the self-test CamProbe picks an eye for each landing of the
// session's cam_probe (staged walls as boxes, or this map's own geometry) and writes a "cam_probe" row.
using System.Text.Json.Serialization;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Utils;
using Vector3 = System.Numerics.Vector3;
using V = CounterStrikeSharp.API.Modules.Utils.Vector;
using DrillCore;

namespace NadeDrill;

/// <summary>The self-test's landing: `line` the flight up to it (the last point the landing), `bounce` its
/// first bounce, `boxes` the solids round it (x0, y0, z0, x1, y1, z1); none: the map's own.</summary>
public sealed class CamProbe
{
    [JsonPropertyName("label")] public string Label { get; set; } = "";
    [JsonPropertyName("at")] public float[] At { get; set; } = Array.Empty<float>();
    [JsonPropertyName("dir")] public float[] Dir { get; set; } = Array.Empty<float>();
    [JsonPropertyName("bounce")] public float[]? Bounce { get; set; }
    [JsonPropertyName("line")] public float[][] Line { get; set; } = Array.Empty<float[]>();
    [JsonPropertyName("boxes")] public float[][]? Boxes { get; set; }

    /// <summary>How far from a towards b before the first box.</summary>
    public float Free(Vector3 a, Vector3 b)
    {
        var (d, best) = (b - a, 1f);
        foreach (var x in Boxes ?? Array.Empty<float[]>())
        {
            var (t0, t1) = (0f, 1f);
            for (var i = 0; i < 3; i++)
            {
                if (MathF.Abs(d[i]) < 1e-6f) { if (a[i] < x[i] || a[i] > x[i + 3]) t0 = 2f; continue; }
                var (p, q) = ((x[i] - a[i]) / d[i], (x[i + 3] - a[i]) / d[i]);
                (t0, t1) = (MathF.Max(t0, MathF.Min(p, q)), MathF.Min(t1, MathF.Max(p, q)));
            }
            if (t0 <= t1) best = MathF.Min(best, t0);
        }
        return best * d.Length();
    }
}

public sealed partial class Session
{
    [JsonPropertyName("cam_probe")] public List<CamProbe>? CamProbe { get; set; }
}

public sealed partial class NadeDrill
{
    const float LineCut = 300f, LandLift = 4f, SeenAt = 0.99f;
    readonly List<(CBeam Beam, Vector3 From, Vector3 To)> _flight = new();
    LandEye? _landEye;
    Vector3? _landFeet;   // the pawn is held there each tick
    float? _slip;
    bool _probed;

    void FlightLine(Vector3 a, Vector3 b)
    {
        if (Marks.Line(a, b, System.Drawing.Color.White, 1.5f) is { } l) _flight.Add((l, a, b));
    }

    /// <summary>How many of the line's pieces stay once its last LineCut u are off.</summary>
    static int Kept(IReadOnlyList<(Vector3 A, Vector3 B)> line)
    {
        var (i, u) = (line.Count, 0f);
        while (i > 0 && u < LineCut) { i--; u += Vector3.Distance(line[i].A, line[i].B); }
        return i;
    }

    /// <summary>The throw's row with the landing view's fields, its eye chosen (CamLand goes there).</summary>
    Dictionary<string, object?> CamRow(float[]? land, Dictionary<string, object?> row)
    {
        (row["cam_slip"], _slip) = (_slip is { } s ? Math.Round(s, 1) : (double?)null, null);
        var line = _flight.Select(f => (f.From, f.To)).ToList();
        var kept = Kept(line);
        Marks.Remove(_flight.Skip(kept).Select(f => f.Beam).ToList());
        _flight.Clear();
        _landEye = null;
        var view = land != null && _camFrom != null
            ? CamPick(new Vector3(land[0], land[1], land[2]), _camDir, _bounceAt, line.Take(kept).ToList(), Free) : null;
        _landEye = view?.Eye;
        CamFields(row, view);
        if (view is { } v) _d.Trace($"landing view: {v.Eye.U:0} u, {(v.Eye.Side is { } d ? $"{d:0} deg off the flight{(v.Eye.Low ? ", low" : "")}" : "above")}, clear {v.Clear}, the line {v.Line:0} deg off");
        return row;
    }

    static (LandEye Eye, bool? Clear, float? Line)? CamPick(Vector3 land, Vector3 dir, float[]? bounce,
        List<(Vector3 A, Vector3 B)> kept, Func<Vector3, Vector3, float?> free)
    {
        var at = land + new Vector3(0, 0, LandLift);
        var lines = new List<Vector3>();
        if (kept.Count > 0) lines.Add(kept[^1].B);
        if (bounce is { Length: 3 } b) lines.Add(new Vector3(b[0], b[1], b[2]));
        // both ways: a trace that starts in a wall, or behind a one-sided face, does not see it
        var eye = LandCam.Pick(at, dir, lines, e => LandCam.OffCentre(e, land, kept) ?? 180f, (a, e) => MathF.Min(free(a, e) ?? float.MaxValue, free(e, a) is { } r && r < Vector3.Distance(a, e) * SeenAt
            ? MathF.Max(0f, Vector3.Distance(a, e) - r) : float.MaxValue));
        bool? clear = free(eye.Eye, at) is { } f ? f >= eye.U * SeenAt : null;
        return (eye, clear, LandCam.OffCentre(eye.Eye, land, kept));
    }

    static void CamFields(Dictionary<string, object?> row, (LandEye Eye, bool? Clear, float? Line)? view)
    {
        row["cam_clear"] = view?.Clear;
        row["cam_u"] = view is { } v ? Math.Round(v.Eye.U) : (double?)null;
        row["cam_side"] = view?.Eye.Side;
        row["cam_line"] = view?.Line is { } l ? Math.Round(l) : (double?)null;
    }

    /// <summary>How far from a towards b nothing solid is; null: no trace on this server.</summary>
    float? Free(Vector3 a, Vector3 b)
    {
        if (_noWallTrace || _d.Me()?.PlayerPawn.Value is not { } me) return null;
        try { return Trace.TraceEndShape(new V(a.X, a.Y, a.Z), new V(b.X, b.Y, b.Z), me, WallLos).Fraction * Vector3.Distance(a, b); }   // AimWall.cs
        catch (Exception e) { _noWallTrace = true; _d.Trace($"no trace ({e.Message}): the landing view where it falls"); return null; }
    }

    /// <summary>Each tick of the landing view: the pawn back on its place.</summary>
    void CamHold()
    {
        if (_landFeet is not { } at || _d.Me()?.PlayerPawn.Value is not { AbsOrigin: { } o } pawn) return;
        _slip = MathF.Max(_slip ?? 0f, Vector3.Distance(at, new Vector3(o.X, o.Y, o.Z)));
        pawn.Teleport(at, null, Vector3.Zero);
    }

    /// <summary>The self-test: one "cam_probe" row a staged landing, once.</summary>
    void CamProbes()
    {
        if (_probed || !_d.Test || _d.Session?.CamProbe is not { } all) return;
        _probed = true;
        foreach (var p in all)
        {
            var line = p.Line.Zip(p.Line.Skip(1), (a, b) => (new Vector3(a), new Vector3(b))).ToList();
            var view = CamPick(new Vector3(p.At), Vector3.Normalize(new Vector3(p.Dir[0], p.Dir[1], 0)), p.Bounce,
                line.Take(Kept(line)).ToList(), p.Boxes != null ? (a, b) => p.Free(a, b) : Free)!.Value;
            var row = new Dictionary<string, object?> { ["event"] = "cam_probe", ["label"] = p.Label, ["at"] = p.At,
                ["eye"] = new[] { view.Eye.Eye.X, view.Eye.Eye.Y, view.Eye.Eye.Z }, ["low"] = view.Eye.Low };
            CamFields(row, view);
            _d.Row(row);
        }
    }
}
