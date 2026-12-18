// The spray pattern, learned from his own bullets: for each bullet of a magazine, where it
// went against his view at that shot (pitch, yaw in degrees: the gun's recoil plus spread).
// From it, the path his crosshair has to trace on screen for every bullet to land on the
// chest (drawn in the world, green), and after a spray where his bullets went (red) and
// what to change, per block of ten bullets.
using System.Drawing;
using System.Numerics;
using System.Text.Json;
using DrillCore;

namespace SprayDrill;

/// <summary>One bullet: his eye and view when it left, and a point it hit (any point on its ray).</summary>
public readonly record struct Shot(Vector3 Eye, float Pitch, float Yaw, Vector3? Impact);

public sealed class Patterns
{
    // weapon -> per bullet [sprays seen, pitch off, yaw off] (running means)
    readonly Dictionary<string, List<float[]>> _m = new();
    readonly string _path;

    public Patterns(string path)
    {
        _path = path;
        try
        {
            if (File.Exists(path) && JsonSerializer.Deserialize<Dictionary<string, List<float[]>>>(File.ReadAllText(path)) is { } m)
                foreach (var (k, v) in m) _m[k] = v;
        }
        catch (Exception) { /* a broken file: learn again */ }
    }

    /// <summary>Learn from one spray (bullets in order) and keep it on disk.</summary>
    public void Learn(string weapon, IReadOnlyList<Shot> shots)
    {
        if (!_m.TryGetValue(weapon, out var p)) _m[weapon] = p = new List<float[]>();
        for (var i = 0; i < shots.Count; i++)
        {
            if (Off(shots[i]) is not { } o) continue;
            while (p.Count <= i) p.Add(new float[3]);
            var b = p[i];
            var n = Math.Min(b[0], 19f);  // a mean over the last ~20 sprays
            b[1] = (b[1] * n + o.X) / (n + 1);
            b[2] = (b[2] * n + o.Y) / (n + 1);
            b[0] = n + 1;
        }
        Save();
    }

    // weapon -> his time scale (the slow-motion ladder), under the key "speed:<weapon>"
    public float Speed(string weapon, float start) =>
        _m.TryGetValue("speed:" + weapon, out var v) && v.Count > 0 && v[0].Length > 0 ? v[0][0] : start;

    public float SetSpeed(string weapon, float x)
    {
        _m["speed:" + weapon] = new List<float[]> { new[] { x } };
        Save();
        return x;
    }

    void Save()
    {
        try { File.WriteAllText(_path, JsonSerializer.Serialize(_m)); } catch (IOException) { }
    }

    /// <summary>Bullets that left his eye within `deg` degrees of the line from his eye to the target:
    /// an angle, so a spray from nearer the bot is judged no looser (idea 1797521996-4).</summary>
    public static int Within(IReadOnlyList<Shot> shots, Vector3 target, float deg) =>
        shots.Count(s => s.Impact is { } p && Deg(p - s.Eye, target - s.Eye) <= deg);

    /// <summary>The angle `u` units span at `dist` units, degrees: the perfect cone of a spot.</summary>
    public static float Cone(float u, float dist) => MathF.Atan2(u, MathF.Max(dist, 1f)) * 180 / MathF.PI;

    static float Deg(Vector3 a, Vector3 b) => MathF.Atan2(Vector3.Cross(a, b).Length(), Vector3.Dot(a, b)) * 180 / MathF.PI;

    /// <summary>The learned offsets of the first `n` bullets, or null while some are unknown.</summary>
    public List<Vector2>? Get(string weapon, int n) =>
        _m.TryGetValue(weapon, out var p) && p.Count >= n && p.Take(n).All(b => b[0] > 0)
            ? p.Take(n).Select(b => new Vector2(b[1], b[2])).ToList() : null;

    /// <summary>(pitch, yaw) of the bullet against his view, degrees; null without an impact.</summary>
    public static Vector2? Off(Shot s) =>
        s.Impact is { } p && Angles(s.Eye, p) is var (pitch, yaw)
            ? new Vector2(pitch - s.Pitch, Wrap(yaw - s.Yaw)) : null;

    public static (float Pitch, float Yaw) Angles(Vector3 from, Vector3 to)
    {
        var d = to - from;
        return ((float)(-Math.Atan2(d.Z, Math.Sqrt(d.X * d.X + d.Y * d.Y)) * 180 / Math.PI),
                (float)(Math.Atan2(d.Y, d.X) * 180 / Math.PI));
    }

    public static Vector3 Dir(float pitch, float yaw)
    {
        float p = pitch * MathF.PI / 180, y = yaw * MathF.PI / 180;
        return new Vector3(MathF.Cos(p) * MathF.Cos(y), MathF.Cos(p) * MathF.Sin(y), -MathF.Sin(p));
    }

    static float Wrap(float a) => ((a % 360f) + 540f) % 360f - 180f;

    /// <summary>The path his crosshair traces for bullet i to land on `target`: the view is
    /// target minus the bullet's offset, and the screen centre follows the recoil by `track`
    /// (view_recoil_tracking), so on screen it is target minus (1 - track) times the offset.
    /// Drawn a little in front of the bot so his model does not hide it.</summary>
    public static void DrawGuide(Vector3 eye, Vector3 target, List<Vector2> offs, float track)
    {
        var (tp, ty) = Angles(eye, target);
        var d = Math.Max(Vector3.Distance(eye, target) - 24f, Vector3.Distance(eye, target) / 2);
        var k = 1f - track;
        Vector3 At(Vector2 o) => eye + Dir(tp - k * o.X, ty - k * o.Y) * d;
        for (var i = 1; i < offs.Count; i++) Marks.Line(At(offs[i - 1]), At(offs[i]), Color.Lime, 0.4f);
        for (var i = 0; i < offs.Count; i += 10) Marks.Cross(At(offs[i]), Color.Lime, 1.5f);  // bullets 1, 11, 21
    }

    /// <summary>His bullets at the bot's distance (red), a line from one to the next.</summary>
    public static void DrawSpray(Vector3 target, IReadOnlyList<Shot> shots)
    {
        Vector3? last = null;
        foreach (var s in shots)
        {
            if (s.Impact is not { } p) continue;
            var at = s.Eye + Vector3.Normalize(p - s.Eye) * Math.Max(Vector3.Distance(s.Eye, target) - 24f, 1f);
            if (last is { } l) Marks.Line(l, at, Color.Red, 0.4f);
            last = at;
        }
    }

    /// <summary>Per block of ten bullets: hits, and where the block went against the chest
    /// (units at his distance, up and right), in words with the fix.</summary>
    public static string Advice(IReadOnlyList<Shot> shots, IReadOnlyList<bool> hit, Vector3 target, List<float[]> miss)
    {
        var parts = new List<string>();
        for (var b = 0; b * 10 < shots.Count; b++)
        {
            var blk = Enumerable.Range(b * 10, Math.Min(10, shots.Count - b * 10)).ToList();
            var hits = blk.Count(i => i < hit.Count && hit[i]);
            float up = 0, right = 0;
            var n = 0;
            foreach (var i in blk)
            {
                if (shots[i].Impact is not { } p) continue;
                var e = shots[i].Eye;
                var at = e + Vector3.Normalize(p - e) * Vector3.Distance(e, target);
                var (_, ty) = Angles(e, target);
                var rightDir = new Vector3(MathF.Sin(ty * MathF.PI / 180), -MathF.Cos(ty * MathF.PI / 180), 0);
                up += at.Z - target.Z;
                right += Vector3.Dot(at - target, rightDir);
                n++;
            }
            if (n > 0) { up /= n; right /= n; }
            miss.Add(new[] { MathF.Round(right, 1), MathF.Round(up, 1) });
            var fix = new List<string>();
            if (up > 8) fix.Add($"{up:0}u high: pull down harder");
            else if (up < -8) fix.Add($"{-up:0}u low: pull down less");
            if (right > 8) fix.Add($"{right:0}u right: pull left");
            else if (right < -8) fix.Add($"{-right:0}u left: pull right");
            parts.Add($"{b * 10 + 1}-{b * 10 + blk.Count}: {hits}/{blk.Count}" + (fix.Count > 0 ? ", " + string.Join(", ", fix) : ""));
        }
        return string.Join("\n", parts);
    }
}
