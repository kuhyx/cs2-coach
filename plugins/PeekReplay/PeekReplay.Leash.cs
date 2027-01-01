// PeekReplay.Leash.cs: once the fight starts the killer stays where the duel is (kuhy, 2026-12-18, Mirage
// spot 4/9 "Bombsite B vs Catwalk": "the bot keeps on escaping me and it turns into chasing it around, so
// yeah I technically do not hit the bot but because I do not manage to catch up to him"). At the engage,
// bot_stop 0 hands him to the game's bot AI, which backs off to cover, repositions or runs; that spot's
// reps ended "timeout_unseen" (engaged on his shot, never seen again) or were won 7-8 s in after a chase.
// The duel he lost in the match is the one at the killer's spot, so from the engage the bot stays within
// LeashU of where he was then: he still strafes, crouches, aims and shoots there (the AI), but a step that
// takes him farther is undone (put back on the edge, his outward speed dropped). The row logs how far he
// got before each pull ("bot_off", at most one tick's step past LeashU) and how many ticks pulled him.
using System.Numerics;
using CounterStrikeSharp.API.Core;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    const float LeashU = 48f;   // a strafe step or two each way: room to fight, none to leave the duel

    float[]? _anchor;           // the bot's feet (x, y) at the engage
    float _botOff;              // the farthest he got from there this rep, before a pull
    int _leashed;               // ticks that pulled him back

    void ResetLeash()
    {
        _anchor = null;
        _botOff = 0f;
        _leashed = 0;
    }

    void Anchor(CCSPlayerController? bot)
    {
        if (bot?.PlayerPawn.Value?.AbsOrigin is { } o) _anchor = new[] { o.X, o.Y };
    }

    /// <summary>Every fight tick: past LeashU from the anchor, back onto its edge, his outward speed gone.</summary>
    void Leash(CCSPlayerController bot)
    {
        if (_anchor is not { } a || bot.PlayerPawn.Value is not { AbsOrigin: { } o } pawn) return;
        float dx = o.X - a[0], dy = o.Y - a[1];
        var d = MathF.Sqrt(dx * dx + dy * dy);
        _botOff = MathF.Max(_botOff, d);
        if (d <= LeashU) return;
        _leashed++;
        float ux = dx / d, uy = dy / d;
        Vector3? vel = null;
        if (pawn.AbsVelocity is { } v)
        {
            var outward = MathF.Max(0f, v.X * ux + v.Y * uy);
            vel = new Vector3(v.X - outward * ux, v.Y - outward * uy, v.Z);
        }
        pawn.Teleport(new Vector3(a[0] + ux * LeashU, a[1] + uy * LeashU, o.Z), null, vel);
    }

    Dictionary<string, object?> LeashRow() => new Dictionary<string, object?>()
    {
        ["leash_u"] = LeashU, ["bot_off"] = _anchor == null ? null : Math.Round(_botOff, 1), ["leashed"] = _leashed, ["gave_input"] = _gave, ["mark_refused"] = _markRefused,
    }.Concat(OffRow()).ToDictionary(kv => kv.Key, kv => kv.Value);  // PeekReplay.Off.cs
}
