// The killer holds his spot through the fight (kuhy, 2026-12-19, Mirage spot 2/2 "Mate down at Underpass", killer
// 951 u off with a P90: "it is literally impossible to do spot 2/2 when the bot goes the fuck away"). At the cue's
// reaction time bot_stop 0 hands the killer to the game's bot AI, and nothing kept him where he stood: in that
// session's demo (cs2coach_trade_20261219_211709) his shots came 41-447 u off his spot (median ~80 u, 210-447 u on
// 4 reps, walking up Underpass), so the swing point the hint rings (226 u away) no longer saw him, and 12 of the
// spot's 41 reps ended missed_unseen. The peeks drill had the same bug and its leash (PeekReplay.Leash.cs); this is
// its port. Review 1797711430 (idea 1797711430-0): with the first hold (48 u, from where he stood at the cue) spot 2
// still ended with the killer on 4 to 26 HP after 72 to 94 damage, "the bot runs off once he's hurt", so now it is
// the leash of the player's own spot (TradeDrill.Leash.cs): from the tick the cue places the killer on his spot
// (s.Killer.Pos) to the rep's end, a step that takes him more than HoldU (24 u) from that spot stops him at that
// edge: put on the nearest point of the circle, at his own height, no view change, only the outward part of his speed
// dropped. He still strafes a step, crouches, aims and shoots (the AI, bot_stop 0 at his react time), but he is not
// going anywhere. Until idea 1798832249-3 a pull put him back ON the spot, a 24 u jump that moved his head from under
// a good crosshair (review 1798832249: 11 pulls, 9 at the far Mid Doors spot, whose two losses had 6 and 2; its two
// trades with none took 1.0 and 0.42 s). A running bot covers under 4 u a tick, so a pull moves him no farther. The
// row logs "killer_drift_u" (his farthest from the spot before a pull; null: no cue), "killer_pulls" (ticks that
// pulled him: one who leans on the edge counts tick after tick), "pull_u" (the farthest one pull moved him; 0: none)
// and "hold_u". A spot with no swing point (Swing.cs, swing_u null) is not held: the AI walking
// into view is the only way he sees the killer there. It is still measured (review 1798832249: 9 of 13 full-speed
// failures were at two such spots, and with killer_drift_u null nobody could tell whether he moved while sitting on
// 35 HP). A swing point learned from his own trades holds the spot again, if the killer's head at s.Killer.Pos is in
// sight from it (the search's own test, which its points pass by construction); out of sight, the leash would keep him
// where he never sees him, so he stays free and the row logs "learned_blocked". Held or free is settled on the cue's
// tick and never changes mid-rep, so a pull never starts with him far past the edge. coach.tradehold checks it. No HUD
// line: nothing is shown.
// Self-test: the killer seldom runs that far, so in a staged miss (TradeDrill.Test.cs: bots stopped, no fight) he is
// once put TestOutU past the edge, toward the player's spot (open: the self-test's killer is in view from it). In
// lap 2's staged miss the point is the first of the map's real spots (Probe.Me) with no sight of him: blocked, put out
// again, no pull. The lap decides, not what this instance staged before: the e2e's hot reload (reload.py) dropped
// that memory, and lap 2 then staged the held case again.
using System.Numerics;
using CounterStrikeSharp.API.Core;

namespace TradeDrill;

public sealed partial class TradeDrill
{
    const float HoldU = 24f;   // one strafe step each way: room to fight, none to leave his spot
    const float InU = 0.05f;   // a pull ends this far inside the edge: float noise at map coordinates pulls no more
    const float TestOutU = 3f; // self-test: put this far past the edge

    float _killerOff;           // his farthest from s.Killer.Pos (2D) before a pull
    float _pullU;               // the farthest one pull moved him
    int _killerPulls;
    bool? _blocked;             // this rep's swing point has no sight of the killer's head (null: not traced yet)
    bool _testOut;              // self-test: he was put past the edge this rep

    void ResetHold() => (_killerOff, _pullU, _killerPulls, _blocked, _testOut) = (-1f, 0f, 0, null, false);

    /// <summary>Every tick from the cue: how far he is from his spot; held, more than HoldU stops him at that edge.</summary>
    void Hold()
    {
        if (_phase != Phase.Live || Current?.Killer.Pos is not { Length: 3 } a
            || Killer() is not { PawnIsAlive: true } k || k.PlayerPawn.Value is not { AbsOrigin: { } o } pawn)
            return;
        float dx = o.X - a[0], dy = o.Y - a[1];
        var d = MathF.Sqrt(dx * dx + dy * dy);
        _killerOff = MathF.Max(_killerOff, d);
        _blocked ??= Blocked(a);
        var free = _blocked == true || _look is { Los: false, At: null };
        if (_d.Test && _testMiss && !_testOut) { TestOut(pawn, a, o.Z); return; }
        if (free || d <= HoldU) return;
        _killerPulls++;
        float nx = dx / d, ny = dy / d;  // away from his spot
        var v = pawn.AbsVelocity;
        float vx = v?.X ?? 0f, vy = v?.Y ?? 0f, away = MathF.Max(0f, vx * nx + vy * ny);
        var edge = new Vector3(a[0] + nx * (HoldU - InU), a[1] + ny * (HoldU - InU), o.Z);
        _pullU = MathF.Max(_pullU, Vector3.Distance(new Vector3(o.X, o.Y, o.Z), edge));
        pawn.Teleport(edge, null, new Vector3(vx - away * nx, vy - away * ny, v?.Z ?? 0f));
    }

    /// <summary>The rep's swing point has no sight of the killer's head at his spot `a` (no point: not blocked).</summary>
    bool Blocked(float[] a)
    {
        var head = new Vector3(a[0], a[1], a[2] + HeadZ);
        var me = _d.Me()?.PlayerPawn.Value;
        bool Hidden(Vector3 feet) => !Swing.SeesFrom(feet + new Vector3(0f, 0f, EyeZ), head, me);
        var at = _look is { Los: false } ? _look.At : null;
        if (_d.Test && _testMiss && _progress!.Lap > 1)  // the self-test's blocked point, by a real trace
            at = _d.Session!.Spots.SelectMany(s => s.Probes).Select(p => At(p.Me)).FirstOrDefault(p => p is { } f && Hidden(f)) ?? at;
        return at is { } x && Hidden(x);
    }

    /// <summary>Self-test, once a staged miss: the killer past the edge toward the player's spot; held, the next
    /// tick pulls him.</summary>
    void TestOut(CBaseEntity pawn, float[] a, float z)
    {
        if (Current?.Me.Pos is not { Length: 3 } m) return;
        _testOut = true;
        var way = Vector2.Normalize(new Vector2(m[0] - a[0], m[1] - a[1])) * (HoldU + TestOutU);
        _d.Trace($"self-test: the killer is put {HoldU + TestOutU:0} u off his spot");
        pawn.Teleport(new Vector3(a[0] + way.X, a[1] + way.Y, z), null, new Vector3(0f, 0f, 0f));
    }

    /// <summary>The rep row's hold fields (TradeDrill.Late.cs LateFields).</summary>
    Dictionary<string, object?> HoldRow() => new()
    {
        ["hold_u"] = HoldU, ["killer_drift_u"] = _killerOff < 0 ? null : MathF.Round(_killerOff, 1), ["killer_pulls"] = _killerPulls,
        ["pull_u"] = _killerOff < 0 ? null : MathF.Round(_pullU, 1), ["learned_blocked"] = _blocked == true,
    };
}
