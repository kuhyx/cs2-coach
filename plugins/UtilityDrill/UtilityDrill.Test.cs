// The self-test's throw: no bot can aim a nade, so the plugin spawns the projectile for the
// bot playing me, from the spot with his match angles (as NadeDrill does it). An HE spawned
// by name never bursts in CS2 (its fuse runs out at rest, 2026-12-17), nor does a molotov, so
// those come from the game's own factories (CHEGrenadeProjectile::Create,
// CMolotovProjectile::Create), found by MatchZy's signatures (gamedata/matchzy.json; each
// once in libserver.so, 2026-12-17): they burst like thrown ones.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Memory.DynamicFunctions;
using CounterStrikeSharp.API.Modules.Timers;
using CounterStrikeSharp.API.Modules.Utils;

namespace UtilityDrill;

public sealed partial class UtilityDrill
{
    const float TestThrowS = 1f;    // the plugin throws this long after the bot is placed
    const float TestOffDeg = 20f;
    const int ShowVisit = 2;        // the self-test presses F8 at this spot visit's first throw
    const string HeCreateSig = "55 4C 89 C1 48 89 E5 41 57 49 89 FF 41 56 49 89 D6";
    const string MolotovCreateSig =
        "55 48 8D 05 ? ? ? ? 48 89 E5 41 57 41 56 41 55 41 54 49 89 FC 53 48 81 EC ? ? ? ? 4C 8D 35 ? ? ? ?";
    // pos, angle, velocity, angular velocity, thrower (his pawn: else a hurt has no attacker), item
    static MemoryFunctionWithReturn<IntPtr, IntPtr, IntPtr, IntPtr, IntPtr, int, CHEGrenadeProjectile>? _heCreate;
    static MemoryFunctionWithReturn<IntPtr, IntPtr, IntPtr, IntPtr, IntPtr, int, CMolotovProjectile>? _molotovCreate;

    /// <summary>An HE or molotov from the game's factory, or null (a flash, or the signature no
    /// longer matches this CS2 build: then by name, as before).</summary>
    CBaseCSGrenadeProjectile? FromFactory(Spot s, CCSPlayerPawn pawn, float[] src, float[] vel)
    {
        if (s.Nade != "hegrenade" && !s.Fire) return null;
        try
        {
            var (p, a, v, w) = (new Vector(src[0], src[1], src[2]).Handle, new QAngle(0, 0, 0).Handle,
                new Vector(vel[0], vel[1], vel[2]).Handle, new Vector(600, 0, 0).Handle);
            CBaseCSGrenadeProjectile? proj = s.Fire
                ? (_molotovCreate ??= new(MolotovCreateSig)).Invoke(p, a, v, w, pawn.Handle, s.Weapon == "weapon_incgrenade" ? 48 : 46)
                : (_heCreate ??= new(HeCreateSig)).Invoke(p, a, v, w, pawn.Handle, 44);
            return proj is { IsValid: true } ? proj : null;
        }
        catch (Exception e)
        {
            _d.Trace($"{s.Nade} factory: {e.Message}");
            return null;
        }
    }

    /// <summary>Self-test traces: every hurt and blind while a throw is live, and where an HE
    /// or a flash burst against the bots, their eyes too (why a throw did nothing).</summary>
    void TestTraces()
    {
        RegisterEventHandler<EventPlayerHurt>((e, _) =>
        {
            if (_d.Test && Live)
                _d.Trace($"hurt: {e.Userid?.PlayerName} by {e.Attacker?.PlayerName} with {e.Weapon}: {e.DmgHealth}");
            return HookResult.Continue;
        });
        RegisterEventHandler<EventPlayerBlind>((e, _) =>
        {
            if (_d.Test && Live)
                _d.Trace($"blind: {e.Userid?.PlayerName} by {e.Attacker?.PlayerName}: {e.BlindDuration:0.0}s");
            return HookResult.Continue;
        });
        RegisterEventHandler<EventHegrenadeDetonate>((e, _) => BurstTrace("HE", e.X, e.Y, e.Z));
        RegisterEventHandler<EventFlashbangDetonate>((e, _) => BurstTrace("flash", e.X, e.Y, e.Z));
    }

    HookResult BurstTrace(string what, float x, float y, float z)
    {
        if (_d.Test)
            _d.Trace($"{what} burst at {x:0},{y:0},{z:0}; bots at " + string.Join(" ", Bots().Select((b, i) =>
                b.PlayerPawn.Value is { AbsOrigin: { } o } p ? $"{o.X:0},{o.Y:0},{o.Z:0} eyes {p.EyeAngles.X:0},{p.EyeAngles.Y:0}"
                    + (Current is { } s && i < s.Bots.Count ? $" (placed {Yaw(s.Bots[i]):0})" : "") : "?")));
        return HookResult.Continue;
    }

    /// <summary>Where the fire started (Burst calls it: no inferno_startburn read, DrillCore.Fires).</summary>
    void FireTrace(Spot s, float x, float y, float z) =>
        _d.Trace($"fire at {x:0},{y:0},{z:0} (match land {string.Join(",", s.Land.Select(c => $"{c:0}") ?? [])}); bots at "
            + string.Join(" ", Bots().Select(b => b.PlayerPawn.Value?.AbsOrigin is { } o ? $"{o.X:0},{o.Y:0},{o.Z:0}" : "?")));

    /// <summary>The bot's throw after TestThrowS; the first throw of the third spot (lap 1) on
    /// F8's match angles first, so that throw does not count.</summary>
    void TestRep(Spot s)
    {
        if (_tally!.Visits == ShowVisit && _tally.Try == 0) AddTimer(TestThrowS / 2, ShowAngles, TimerFlags.STOP_ON_MAPCHANGE);
        AddTimer(TestThrowS, () => TestThrow(s), TimerFlags.STOP_ON_MAPCHANGE);
    }

    /// <summary>CS:GO's throw from the spot with his match velocity; the first throw of every
    /// other spot, from the first, TestOffDeg off in yaw (only the one that counts: a later lap's
    /// are exact), but at a spot whose bots react (React.cs): that throw is exact, so they see it.</summary>
    void TestThrow(Spot s)
    {
        if (_phase != Phase.Ready || _d.Me() is not { } me || me.PlayerPawn.Value is not { } pawn
            || s.Pos is not { Length: 3 } pos || s.Ang is not { Length: 2 } ang) return;
        var off = _tally!.Visits % 2 == 0 && _tally.Counts && !_react ? TestOffDeg : 0f;
        var (src, vel) = Throw.From(pos, ang[0], ang[1] + off, s.Vel);
        var factory = FromFactory(s, pawn, src, vel);
        var proj = factory ?? Utilities.CreateEntityByName<CBaseCSGrenadeProjectile>(Throw.Projectile(s.Nade));
        if (proj == null)
        {
            _d.Trace("could not create " + Throw.Projectile(s.Nade));
            return;
        }
        proj.InitialPosition.X = src[0]; proj.InitialPosition.Y = src[1]; proj.InitialPosition.Z = src[2];
        proj.InitialVelocity.X = vel[0]; proj.InitialVelocity.Y = vel[1]; proj.InitialVelocity.Z = vel[2];
        proj.Elasticity = 0.33f;
        proj.GravityScale = proj.ActualGravityScale = Throw.Gravity;
        proj.IsLive = false;
        proj.Teleport(new Vector(src[0], src[1], src[2]), new QAngle(0, 0, 0), new Vector(vel[0], vel[1], vel[2]));
        if (factory == null)
        {
            proj.DispatchSpawn();
            if (s.Weapon == "weapon_incgrenade") new CMolotovProjectile(proj.Handle).IsIncGrenade = true;
            proj.AcceptInput("InitializeSpawnFromWorld", pawn, pawn);
        }
        proj.TeamNum = pawn.TeamNum;
        proj.Thrower.Raw = me.PlayerPawn.Raw;
        proj.OriginalThrower.Raw = me.PlayerPawn.Raw;
        proj.OwnerEntity.Raw = me.PlayerPawn.Raw;
        var fuse = s.Fire ? 2f : 1.5f;
        var now = Server.CurrentTime;
        if (proj.DetonateTime <= now || proj.DetonateTime > now + 5f) proj.DetonateTime = now + fuse;
        _d.Trace($"test throw {s.Nade}{(factory != null ? " (factory)" : "")}{(off != 0 ? $" {off} deg off" : "")}: vel {vel[0]:0},{vel[1]:0},{vel[2]:0}");
        Thrown(proj);
        AddTimer(fuse + 1f, () =>
        {
            if (_proj == proj && proj.IsValid)
                _d.Trace($"no burst {fuse + 1f}s after the throw: at {proj.AbsOrigin}, detonate in {proj.DetonateTime - Server.CurrentTime:0.0}s, live {proj.IsLive}");
        }, TimerFlags.STOP_ON_MAPCHANGE);
        AddTimer(0.1f, () =>
        {
            if (_proj != proj) return;
            var v = proj.AbsVelocity;
            if (MathF.Abs(v.X) + MathF.Abs(v.Y) + MathF.Abs(v.Z) < 1f)
                proj.Teleport(null, null, new System.Numerics.Vector3(vel[0], vel[1], vel[2]));
        }, TimerFlags.STOP_ON_MAPCHANGE);
    }
}
