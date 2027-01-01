// Where to swing when the killer is out of sight from his spot (review 1797609737, Swing.cs). At a spot's first rep
// (the map's world loaded, his pawn placed) the plugin traces his eye to the killer's head; blocked, it finds the
// nearest point within 250 u he can walk to and see him from. A hinted rep (TradeDrill.Hint.cs) then draws a green
// ring on the floor there with a post to eye height, kept through the fight (the red line goes at the cue), and its
// hint line says "swing 120 u right to see him (green ring)". Every rep row logs "los_from_start" (null: no trace)
// and "swing_u" (0 in sight, null none found within 250 u and none learned from his trades, TradeDrill.Learn.cs). The self-test's first spot carries the map's real spots
// as "probes" (coach.tradeswing): each is traced once and logged {event: "swing_probe", label, los_from_start, swing_u}.
using System.Drawing;
using System.Text.Json.Serialization;
using CounterStrikeSharp.API.Core;
using DrillCore;
using V3 = System.Numerics.Vector3;

namespace TradeDrill;

/// <summary>A real spot of the map, traced by the self-test.</summary>
public sealed class Probe
{
    [JsonPropertyName("label")] public string Label { get; set; } = "";
    [JsonPropertyName("me")] public float[] Me { get; set; } = Array.Empty<float>();
    [JsonPropertyName("killer")] public float[] Killer { get; set; } = Array.Empty<float>();
}

public sealed partial class Spot
{
    [JsonPropertyName("probes")] public List<Probe> Probes { get; set; } = new();
}

public sealed partial class TradeDrill
{
    const float RingR = 16f;

    readonly Dictionary<Spot, Look> _looks = new();
    Look _look;
    bool _probed;
    readonly List<CBeam> _ringBeams = new();

    static V3? At(float[]? p) => p is { Length: 3 } ? new V3(p[0], p[1], p[2]) : null;

    /// <summary>Entering Wait: the spot's look, traced once.</summary>
    void LookAt(Spot s)
    {
        var pawn = _d.Me()?.PlayerPawn.Value;
        if (!_looks.TryGetValue(s, out _look) && At(s.Me.Pos) is { } me && At(s.Killer.Pos) is { } k)
        {
            _look = _looks[s] = SwingLook(s, me, k, pawn);  // TradeDrill.Learn.cs
            _d.Trace($"look: {s.Label}: los {_look.Los}, swing {_look.U:0} u at {_look.At}");
            NoReach(_look, s.Label, s.Me.Pos, s.Killer.Pos, _progress?.Current + 1);  // TradeDrill.Reach.cs
        }
        if (_progress != null) _progress.Standing[_progress.Current] = _look.Los == true;  // Model.Lap.cs: clean spots
        FirstRing();  // TradeDrill.Learn.cs
        if (!_d.Test || _probed || s.Probes.Count == 0) return;
        _probed = true;
        foreach (var p in s.Probes)
            if (At(p.Me) is { } pm && At(p.Killer) is { } pk && Swing.Find(pm, pk, pawn) is var l)
            {
                _d.Row(new Dictionary<string, object?> { ["event"] = "swing_probe", ["label"] = p.Label }.Concat(Fields(l))
                    .ToDictionary(kv => kv.Key, kv => kv.Value));
                NoReach(l, p.Label, p.Me, p.Killer, null);
            }
    }

    static Dictionary<string, object?> Fields(Look l) => new()
    {
        ["los_from_start"] = l.Los, ["swing_u"] = l.Los == true ? 0 : l.U is { } u ? MathF.Round(u) : null,
    };

    /// <summary>The rep row's sight fields (TradeDrill.Late.cs LateFields).</summary>
    Dictionary<string, object?> SwingFields()
    {
        var f = Fields(_look);
        (f["swing_learned"], f["ring"]) = (_look.Learned, _ringShown);
        return f;
    }

    /// <summary>Out of sight, a hinted or a first rep: the green ring where he sees the killer.</summary>
    void Ring()
    {
        if (_look is not { Los: false, At: { } at }) return;
        _ringShown = true;
        for (var i = 0; i < 12; i++)
        {
            float a0 = MathF.Tau * i / 12, a1 = MathF.Tau * (i + 1) / 12;
            if (Marks.Line(at + new V3(RingR * MathF.Cos(a0), RingR * MathF.Sin(a0), 2), at + new V3(RingR * MathF.Cos(a1), RingR * MathF.Sin(a1), 2), Color.Lime, 1.5f) is { } b)
                _ringBeams.Add(b);
        }
        if (Marks.Line(at + new V3(0, 0, 2), at + new V3(0, 0, HeadZ), Color.Lime, 1.5f) is { } post) _ringBeams.Add(post);
    }

    /// <summary>The hint line's swing part, "" in sight or none found.</summary>
    string SwingText(Spot s) => _look is { Los: false, At: { } at } && At(s.Me.Pos) is { } me
        ? ", " + Swing.Way(me, at, s.Me.Ang is { Length: 2 } g ? g[1] : 0f) + " (green ring)" : "";

    void HideRing()
    {
        Marks.Remove(_ringBeams.ToList());
        _ringBeams.Clear();
    }
}
