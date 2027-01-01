// PeekReplay: where the bot came against his crosshair at his first sight of him (idea 1797601701-1; review
// 1797601701: 10 B vs Catwalk losses had no shot, 5 in a row, the bot from the second angle). FirstSight
// (PeekReplay.Sight.cs) takes the view-angle offset from his eye's view to the bot's head: "sight_dyaw" (+: the
// head LEFT of his crosshair) and "sight_dpitch" (+: his crosshair too high, the head under it), on every rep row
// (null: no sight). HUD budget: no new line. A "lost" rep with no shot says it in its headline, in place of
// "LOST" (Told): "LOST: he came 31° LEFT of your crosshair". The end of the block (Finish: time up, all cleared)
// takes each spot's mean of both from this session's rows in results.jsonl (so a hot reload loses none), logs it
// on the end row ("sight_avg": {label: [dpitch, dyaw, reps]}, coach.peeksight) and lists it on the Done screen.
using System.Numerics;
using System.Text.Json;
using CounterStrikeSharp.API.Core;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    const double OnCrossDeg = 2;  // within this he came on the crosshair
    const int AvgLines = 6;       // the Done screen's spots, the largest yaw first
    double? _sightDpitch, _sightDyaw;
    Dictionary<string, double[]>? _sightAvg;  // the end row's, for the Done screen

    /// <summary>Degrees from a view (Source: pitch + down, yaw + left) at eye to the point head: (dpitch, dyaw),
    /// dpitch + the view above it (too high), dyaw + the point left of the view.</summary>
    public static (double Pitch, double Yaw) Offset(Vector3 eye, float pitch, float yaw, Vector3 head)
    {
        double dx = head.X - eye.X, dy = head.Y - eye.Y, dz = head.Z - eye.Z;
        var wantYaw = Math.Atan2(dy, dx) * 180 / Math.PI;
        var wantPitch = -Math.Atan2(dz, Math.Sqrt(dx * dx + dy * dy)) * 180 / Math.PI;
        return (Math.Round(wantPitch - pitch, 1), Math.Round(((wantYaw - yaw) % 360 + 540) % 360 - 180, 1));
    }

    /// <summary>His view against the bot's head now (Offset), and the distance to it; null without pawns.</summary>
    (double Pitch, double Yaw, float Dist)? HeadOffset(CCSPlayerController me, CCSPlayerController bot)
    {
        if (me.PlayerPawn.Value is not { AbsOrigin: { } o } mp || bot.PlayerPawn.Value is not { AbsOrigin: { } b } bp) return null;
        var eye = new Vector3(o.X, o.Y, o.Z + (mp.ViewOffset?.Z is > 0 and var ez ? ez : EyeZ));
        var head = new Vector3(b.X, b.Y, b.Z + (bp.ViewOffset?.Z is > 0 and var hz ? hz : EyeZ));
        var (pitch, yaw) = Offset(eye, mp.EyeAngles.X, mp.EyeAngles.Y, head);
        return (pitch, yaw, Vector3.Distance(eye, head));
    }

    /// <summary>FirstSight: his view against the bot's head now.</summary>
    void SightOffset(CCSPlayerController me, CCSPlayerController bot)
    {
        if (HeadOffset(me, bot) is not { } o) return;
        (_sightDpitch, _sightDyaw) = (o.Pitch, o.Yaw);
        _sightOnDeg = OnDegAt(o.Dist);  // PeekReplay.Bias.cs
    }

    /// <summary>The headline of a "lost" rep with no shot, once he had seen him (Told, before "LOST").</summary>
    string? CameTold(string result) => result != "lost" || _shots > 0 || _sightDyaw is not { } y ? null
        : Math.Abs(y) < OnCrossDeg ? "LOST: he came on your crosshair, no shot"
        : $"LOST: he came {Math.Abs(y):0}° {(y > 0 ? "LEFT" : "RIGHT")} of your crosshair";

    /// <summary>Finish: each spot's mean (dpitch, dyaw) and reps over this session's rows with a sight, not an
    /// away one (the end row's "sight_avg"); kept for the Done screen.</summary>
    Dictionary<string, double[]> SightAvg()
    {
        var by = new Dictionary<string, List<(double P, double Y)>>();
        if (_d.Session is { } s)
            foreach (var line in ReadRows())
            {
                try
                {
                    var r = JsonDocument.Parse(line).RootElement;
                    if (Str(r, "session") != s.Id || Str(r, "map") != s.Map || Str(r, "result") is not { } res || NoTry(res)
                        || Num(r, "sight_dpitch") is not { } p || Num(r, "sight_dyaw") is not { } y) continue;
                    var label = Str(r, "label") ?? "";
                    (by.TryGetValue(label, out var l) ? l : by[label] = new()).Add((p, y));
                }
                catch (JsonException) { }  // a torn line
            }
        return _sightAvg = by.ToDictionary(kv => kv.Key,
            kv => new[] { Math.Round(kv.Value.Average(o => o.P), 1), Math.Round(kv.Value.Average(o => o.Y), 1), kv.Value.Count });
    }

    IEnumerable<string> ReadRows()
    {
        try
        {
            return Folded(File.ReadAllLines(Path.Combine(_d.Dir, "results.jsonl")));  // PeekReplay.Chat.cs
        }
        catch (IOException)
        {
            return Array.Empty<string>();
        }
    }

    static string? Str(JsonElement r, string k) => r.TryGetProperty(k, out var v) && v.ValueKind == JsonValueKind.String ? v.GetString() : null;
    static double? Num(JsonElement r, string k) => r.TryGetProperty(k, out var v) && v.ValueKind == JsonValueKind.Number ? v.GetDouble() : null;

    /// <summary>The Done screen's lines: his crosshair against the head at first sight, per spot.</summary>
    string OffsetHud()
    {
        var avg = (_sightAvg ?? new()).OrderByDescending(kv => Math.Abs(kv.Value[1])).ToList();
        if (avg.Count == 0) return "";
        var lines = avg.Take(AvgLines).Select(kv => $"\n{kv.Key}: {Math.Abs(kv.Value[0]):0.0}° {(kv.Value[0] > 0 ? "HIGH" : "LOW")}, "
            + $"{Math.Abs(kv.Value[1]):0}° {(kv.Value[1] > 0 ? "RIGHT" : "LEFT")} ({kv.Value[2]:0} reps)");
        return "\nYour crosshair at first sight, average:" + string.Concat(lines) + (avg.Count > AvgLines ? $"\n+{avg.Count - AvgLines} more spots" : "");
    }
}
