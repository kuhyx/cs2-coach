// The self-test's throw: no bot can aim a nade, so the plugin spawns the projectile for the
// bot playing me, from the spot with his match angles (as NadeDrill does it). An HE spawned
// by name never bursts in CS2 (its fuse runs out at rest, 2026-12-17), so the self-test
// stages flashes and molotovs only (coach.utildrill.test_stage); his own HEs burst as thrown.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Timers;
using CounterStrikeSharp.API.Modules.Utils;

namespace UtilityDrill;

public sealed partial class UtilityDrill
{
    const float TestThrowS = 1f;    // the plugin throws this long after the bot is placed
    const float TestOffDeg = 20f;

    /// <summary>CS:GO's throw from the spot with his match velocity; the first throw of every
    /// other spot TestOffDeg off in yaw.</summary>
    void TestThrow(Spot s)
    {
        if (_phase != Phase.Ready || _d.Me() is not { } me || me.PlayerPawn.Value is not { } pawn
            || s.Pos is not { Length: 3 } pos || s.Ang is not { Length: 2 } ang) return;
        var off = _tally!.Visits % 2 == 1 && _tally.Try == 0 ? TestOffDeg : 0f;
        var (src, vel) = Throw.From(pos, ang[0], ang[1] + off, s.Vel);
        var proj = Utilities.CreateEntityByName<CBaseCSGrenadeProjectile>(Throw.Projectile(s.Nade));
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
        proj.DispatchSpawn();
        if (s.Weapon == "weapon_incgrenade") new CMolotovProjectile(proj.Handle).IsIncGrenade = true;
        proj.AcceptInput("InitializeSpawnFromWorld", pawn, pawn);
        proj.TeamNum = pawn.TeamNum;
        proj.Thrower.Raw = me.PlayerPawn.Raw;
        proj.OriginalThrower.Raw = me.PlayerPawn.Raw;
        proj.OwnerEntity.Raw = me.PlayerPawn.Raw;
        var fuse = s.Fire ? 2f : 1.5f;
        var now = Server.CurrentTime;
        if (proj.DetonateTime <= now || proj.DetonateTime > now + 5f) proj.DetonateTime = now + fuse;
        _d.Trace($"test throw {s.Nade}{(off != 0 ? $" {off} deg off" : "")}: vel {vel[0]:0},{vel[1]:0},{vel[2]:0}");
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
