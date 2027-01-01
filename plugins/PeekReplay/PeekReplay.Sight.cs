// PeekReplay.Sight.cs: each rep's game times for the demo parser (coach.drilldemo, review 1797519465: no
// demo data reached the review). Server.CurrentTime is the demo's game_time, so the coach finds the rep's
// first shot in the session's GOTV demo, his view at his first sight of the bot and his speed at the
// shot. The demo has no bot in it (demoparser2), so the bot's place at that sight comes from here.
// First sight is his eye seeing the bot's head (the crosshair drill's traces, XhairReplay/Sight.cs, linked
// in PeekReplay.csproj), not the radar's spotting, which flags a bot behind boxes (review 1797519772);
// the radar only when the server has no trace ("sight": trace|spotted). A swing rep's waits (MaySee, Swing.cs).
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    float? _sightGt, _shotGt;   // his first sight of the bot; his first shot
    float[]? _sightAt;          // the bot's feet then
    string? _sightBy;           // trace or spotted

    void ResetSight()
    {
        _sightGt = _shotGt = _killerShotGt = null;
        _sightAt = null;
        _sightBy = null;
        _sightDpitch = _sightDyaw = null;  // PeekReplay.Offset.cs
        BiasStart();  // PeekReplay.Bias.cs
        FirstOffStart();  // PeekReplay.FirstOff.cs
    }

    /// <summary>Every tick of a rep: the first one he sees the bot's head on.</summary>
    void FirstSight(CCSPlayerController me, CCSPlayerController bot, float now)
    {
        if (_sightGt != null || !MaySee(me, bot, now) || bot.PlayerPawn.Value?.AbsOrigin is not { } o) return;
        var head = XhairReplay.Sight.HeadVisible(me, bot);
        if (!(head ?? Game.Spotted(bot, me))) return;
        _sightGt = now;
        _sightAt = new[] { o.X, o.Y, o.Z };
        _sightBy = head == null ? "spotted" : "trace";
        SightOffset(me, bot);  // PeekReplay.Offset.cs
    }

    static double? Gt(float? t) => t is { } v ? Math.Round(v, 3) : null;

    /// <summary>The row's game time fields.</summary>
    Dictionary<string, object?> SightRow(string label, string result) => new Dictionary<string, object?>()
    {
        ["rep_gt"] = Gt(_repStart), ["sight_gt"] = Gt(_sightGt), ["shot_gt"] = Gt(_shotGt),
        ["sight_at"] = _sightAt?.Select(v => Math.Round(v, 1)).ToArray(), ["sight"] = _sightBy,
        ["sight_dpitch"] = _sightDpitch, ["sight_dyaw"] = _sightDyaw,
    }.Concat(BiasRow(label, result)).Concat(AimRow(label, result)).Concat(FirstOffRow(label, result)).Concat(TriggerRow(result)).Concat(EarlyRow()).ToDictionary(kv => kv.Key, kv => kv.Value);  // Bias.cs, Aim.cs, FirstOff.cs, Trigger.cs, Early.cs
}
