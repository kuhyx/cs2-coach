// NadeDrill: a jump the server held is no throw of his (review 1797770120: rows 10, 11, 13 and 15 of
// T A Site, a jumpthrow: the jump pressed within 94 ms of the release, yet 0 u/s up at it; 4 misses and
// a SAME MISS AGAIN put on him, for what he said in chat: "I have to move around first before I can
// jump", "when i crouch i am stuck"). Every throw comes after Game.Freeze (the camera, the picture) and
// a Teleport by Game.Place: the pawn may come back off the ground, in the floor or ducked.
// Settle, after each place: him Lift u over the floor under him (a hull trace), falling 10 u/s, so the
// game stands him on the ground itself; the next tick walking again (MoveType, m_nActualMoveType). His
// state (move types, FL_ONGROUND, the ground entity, the duck) at the place and LaterS on is traced
// and goes on the throw's row ("placed", with "floor": how far over the floor the place put him).
// A jumpthrow lineup's throw with the jump pressed within Held.Ms of the release, under Held.Vz up and
// his feet not up Held.Rise since the press (a late release near the top is fast neither) was held by
// the server: its projectile goes, a row {"event": "jump_blocked", ...} with no "landed" (no score, no
// miss; Tally.Record is never called: no try used, no help ladder, no Drift, SameMiss or Bias), the one
// sentence "THE SERVER HELD YOU: not your throw, again", and he is placed again on the same try.
// Self-test (coach.nadeheld): the staged spot's first throw is faked held (jump -16 ms, 0 u/s up, no
// rise). The bot cannot press jump or crouch: KickS after each place it is kicked up KickVz (Teleport
// velocity, the game's movement must carry it) and its rise and speed KickReadS on go on the row.
using System.Numerics;
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Timers;
using CounterStrikeSharp.API.Modules.Utils;
using DrillCore;
using V = CounterStrikeSharp.API.Modules.Utils.Vector;

namespace NadeDrill;

public static class Held
{
    public const float Ms = 150f, Vz = 50f, Rise = 2f;
    public const float Lift = 2f, StepUp = 18f, Drop = 64f, LaterS = 0.2f, KickS = 0.3f, KickVz = 200f, KickReadS = 0.05f;
    public const string Test = " (held)";   // the staged spot's label ends so (coach.nadeheld.HELD)
    public const string Text = "THE SERVER HELD YOU: not your throw, again";

    /// <summary>A jumpthrow lineup's throw the server held (see the file).</summary>
    public static bool Is(bool jumps, float? jumpMs, float vz, float rise) =>
        jumps && jumpMs is { } ms && MathF.Abs(ms) <= Ms && vz < Vz && rise < Rise;
}

public sealed partial class NadeDrill
{
    static readonly TraceOptions Body = new() { InteractsWith = Masks.PlayerSolid };
    float? _jumpZ;                              // his feet at the jump press (Release.cs)
    Dictionary<string, object?>? _settled;      // the row's "placed"
    readonly HashSet<string> _heldTest = new(); // self-test: the staged spots held once

    /// <summary>His feet's z at a jump press (Keys).</summary>
    void JumpZ() => _jumpZ = _d.Me()?.PlayerPawn.Value?.AbsOrigin?.Z;

    /// <summary>After a place: on the floor, walking, his state traced (see the file); `rep`: StartRep's.</summary>
    void Settle(CCSPlayerController me, bool rep = false)
    {
        if (me.PlayerPawn.Value is not { AbsOrigin: { } o } pawn) return;
        var (x, y, z) = (o.X, o.Y, o.Z);
        var at = State(pawn);
        var down = Trace.TraceHullShape(new V(x, y, z + Held.StepUp), new V(x, y, z - Held.Drop),
            new V(-16f, -16f, 0f), new V(16f, 16f, 72f - Held.StepUp), pawn, Body);
        var floor = down.Fraction is > 0f and < 1f && !down.IsAllSolid ? down.EndPos.Z : (float?)null;
        if (floor is { } f) pawn.Teleport(new Vector3(x, y, f + Held.Lift), null, new Vector3(0, 0, -10f));
        var n = _rep;
        Server.NextFrame(() => { if (me.IsValid && n == _rep) Game.Freeze(me, false); });
        _settled = rep || _settled == null ? new() : _settled;
        (_settled["at"], _settled["floor"]) = (at, floor is { } g ? Math.Round(z - g, 1) : null);
        _d.Trace($"placed: {Said(at)}, {(floor is { } h ? $"{z - h:0.0} u over the floor" : "no floor under him")}");
        AddTimer(Held.LaterS, () =>
        {
            if (n != _rep || _settled is not { } st || me.PlayerPawn.Value is not { } p) return;
            st["later"] = State(p);
            _d.Trace($"placed {Held.LaterS} s on: {Said((Dictionary<string, object?>)st["later"]!)}");
        }, TimerFlags.STOP_ON_MAPCHANGE);
        ViewWatch(me, pawn, _settled);   // Placed.cs
        if (rep && _d.Test) AddTimer(Held.KickS, () => Kick(me, n), TimerFlags.STOP_ON_MAPCHANGE);
    }

    static Dictionary<string, object?> State(CCSPlayerPawn p)
    {
        static string N(MoveType_t m) => m.ToString().Replace("MOVETYPE_", "");
        var m = p.MovementServices is { } ms ? new CCSPlayer_MovementServices(ms.Handle) : null;
        return new()
        {
            ["move"] = $"{N(p.MoveType)}/{N(p.ActualMoveType)}", ["ground"] = ((PlayerFlags)p.Flags).HasFlag(PlayerFlags.FL_ONGROUND),
            ["ground_ent"] = p.GroundEntity.IsValid, ["duck"] = m is null ? null : Math.Round(m.DuckAmount, 2), ["ducked"] = m?.Ducked,
        };
    }

    static string Said(Dictionary<string, object?> s) =>
        $"{s["move"]} {((bool)s["ground"]! ? "ground" : "air")}{((bool)s["ground_ent"]! ? " ent" : "")} duck {s["duck"]}{(s["ducked"] is true ? " ducked" : "")}";

    /// <summary>Self-test: the bot kicked up KickVz; its rise and speed up KickReadS on (the row's "jump").</summary>
    void Kick(CCSPlayerController me, int n)
    {
        if (n != _rep || _phase != Phase.Ready || me.PlayerPawn.Value is not { AbsOrigin: { } o } pawn) return;
        var z = o.Z;
        pawn.Teleport(null, null, new Vector3(0, 0, Held.KickVz));
        AddTimer(Held.KickReadS, () =>
        {
            if (n != _rep || _settled is not { } st || me.PlayerPawn.Value is not { AbsOrigin: { } p } pw) return;
            st["jump"] = new[] { Math.Round(p.Z - z, 1), Math.Round(pw.AbsVelocity.Z) };
            _d.Trace($"test: kicked up {Held.KickVz:0}: {p.Z - z:0.0} u up, {pw.AbsVelocity.Z:0} u/s after {Held.KickReadS} s");
        }, TimerFlags.STOP_ON_MAPCHANGE);
    }

    /// <summary>The row's "placed" (Bias.cs Aimed).</summary>
    void Settled(Dictionary<string, object?> row) => row["placed"] = _settled;

    /// <summary>At the projectile (Thrown, after ReleaseAt): a throw the server held is none of his
    /// (see the file); true when so.</summary>
    bool HeldThrow(Spot s, CBaseCSGrenadeProjectile proj, float z)
    {
        if (_d.Test && s.Label.EndsWith(Held.Test) && _heldTest.Add(s.Label)) (_jumpMs, _vz, _jumpZ) = (-16f, 0f, z);
        var rise = z - (_jumpZ ?? z);
        if (_tally == null || !Held.Is(s.Jumps, _jumpMs, _vz, rise)) return false;
        _proj = null;
        if (proj.IsValid) proj.Remove();
        _phase = Phase.Pause;
        _d.Row(new Dictionary<string, object?>
        {
            ["event"] = "jump_blocked", ["jump_blocked"] = true, ["spot"] = _tally.Current + 1, ["label"] = s.Label, ["view"] = _view,
            ["level"] = _tally.Level, ["try"] = _tally.Try, ["jump_ms"] = _jumpMs is { } j ? Math.Round(j) : null,
            ["vz"] = Math.Round(_vz), ["rise"] = Math.Round(rise, 1), ["placed"] = _settled,
        });
        _d.Trace($"held: jump {_jumpMs:0} ms off the release, {_vz:0} u/s up, {rise:0.0} u risen: no throw, placed again");
        _d.Flash(Held.Text, PauseS);
        Later(PauseS);
        return true;
    }
}
