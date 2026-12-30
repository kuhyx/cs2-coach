// NadeDrill's marks and placing: a call's spawn, the training-map marks, F8's exact angles,
// and the self-test's throw (CS:GO's throw formula, Model.cs Throw). The rest: NadeDrill.cs.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Timers;
using CounterStrikeSharp.API.Modules.Utils;
using System.Drawing;
using Vector3 = System.Numerics.Vector3;
using DrillCore;

namespace NadeDrill;

public sealed partial class NadeDrill
{
    /// <summary>A call starts at his side's spawn: the lineup's weapon, facing as the spawn does.</summary>
    static Side? Spawn(Spot s)
    {
        var name = s.SideName == "T" ? "info_player_terrorist" : "info_player_counterterrorist";
        if (Utilities.FindAllEntitiesByDesignerName<CBaseEntity>(name).FirstOrDefault() is not { AbsOrigin: { } o } e) return null;
        return new Side { Weapon = s.Weapon, Pos = new[] { o.X, o.Y, o.Z }, Ang = new[] { 0f, e.AbsRotation?.Y ?? 0f } };
    }

    /// <summary>The training-map marks for this view, drawn to be seen (kuhy: "the spot from which
    /// to throw should be a point, if I have to run it should be a line on the ground, WHERE to aim
    /// should be shown graphically too with the clearly visible point"): the stand
    /// pillar (blue), the run line (orange, a moving lineup), the aim circle (yellow, a red dot in
    /// it) and the landing ring (green); learn and hints all, fade all but the pillar (the run and
    /// the aim gone after FadeS), blind the landing ring, a call none.</summary>
    void DrawMarks(Spot s)
    {
        Marks.Clear();
        _pillar = null;
        _pillarAt = null;
        StandRing(s);   // StandOff.cs
        if (_view == "call") return;
        var full = _view is "learn" or "hints";   // the place to stand: these only
        var how = full || (_view == "fade" && !_faded);   // the run and the aim: fade's for FadeS
        if (s.Pos is { Length: 3 } p)
        {
            var at = new Vector3(p[0], p[1], p[2]);
            if (full)
            {
                _pillarAt = at;   // the pillar: PillarNear, once he is out of it
                Marks.Ring(at, 8f, Color.DeepSkyBlue, 16, 2f);
                Marks.Ring(at, 16f, Color.DeepSkyBlue, 24, 1.2f);
            }
            if (how && s.RunEnd() is { } r)
            {
                var end = new Vector3(r[0], r[1], r[2] + 2f);
                var dir = Vector3.Normalize(end - at with { Z = end.Z });
                var side = new Vector3(-dir.Y, dir.X, 0) * 10f;
                Marks.Line(at + new Vector3(0, 0, 2f), end, Color.Orange, 4f);
                Marks.Line(end, end - dir * 14f + side, Color.Orange, 3f);
                Marks.Line(end, end - dir * 14f - side, Color.Orange, 3f);
            }
        }
        Marks.Ring(new Vector3(s.Land[0], s.Land[1], s.Land[2]), s.Radius, Color.LimeGreen, 32, 2f);
        Marks.Line(new Vector3(s.Land[0], s.Land[1], s.Land[2]), new Vector3(s.Land[0], s.Land[1], s.Land[2] + 120f), Color.LimeGreen, 2f);
        if (how || _view == "nudge" && !_faded) AimCross(s, Color.Yellow, AimReach(s));   // nudge: the aim only (Help.cs); above the floor (Ground.cs), short of a wall (AimWall.cs)
    }

    const float PillarHideR = 20f, PillarShowR = 32f;   // in it: hidden; out again: back
    CBeam? _pillar;
    Vector3? _pillarAt;

    /// <summary>The stand pillar drawn or taken away (kuhy: "while I am in the blue cone hide the
    /// cone itself so it does not obstruct yellow target").</summary>
    void Pillar(bool on)
    {
        if (on && _pillar == null && _pillarAt is { } at)
            _pillar = Marks.Line(at, at + new Vector3(0, 0, 90f), Color.DeepSkyBlue, 3f);
        else if (!on && _pillar is { } b)
        {
            Marks.Remove(new[] { b });
            _pillar = null;
        }
    }

    /// <summary>Each tick he may throw: the pillar hidden while he stands in it.</summary>
    void PillarNear()
    {
        NudgeNear();   // CallNudge.cs
        if (_view == "call" || _pillarAt is not { } at || _d.Me()?.PlayerPawn.Value?.AbsOrigin is not { } o) return;
        var d = MathF.Sqrt((o.X - at.X) * (o.X - at.X) + (o.Y - at.Y) * (o.Y - at.Y));
        if (d < PillarHideR) Pillar(false);
        else if (d > PillarShowR) Pillar(true);
    }

    void ShowAngles()
    {
        if (_phase != Phase.Ready || Current is not { Pos: not null, Ang: not null } s || _d.Me() is not { } me) return;
        Game.Place(me, s.Start(exact: true));
        Settle(me);   // Held.cs
        (_shown, _placed) = (true, s.Ang);
        _view = "learn";
        DrawMarks(s);
        _d.Flash("Exact angles: this throw does not count", 2f);
    }

    /// <summary>His projectile appears: that is the throw (the self-test spawns its own).</summary>
    void OnSpawned(CEntityInstance ent)
    {
        if (_d.Test || _phase != Phase.Ready || !ent.DesignerName.EndsWith("_projectile")) return;
        var proj = new CBaseCSGrenadeProjectile(ent.Handle);
        Server.NextFrame(() =>
        {
            // Thrower is set after the spawn; the drill has one player, so an unset one is his.
            if (_phase != Phase.Ready || !proj.IsValid || !proj.DesignerName.EndsWith("_projectile")) return;
            var mine = _d.Me()?.PlayerPawn.Value is not { } pawn || !proj.Thrower.IsValid || proj.Thrower.Index == pawn.Index;
            if (mine) Thrown(proj);
        });
    }

    void Thrown(CBaseCSGrenadeProjectile proj)
    {
        Unpause(Server.CurrentTime);   // thrown with the scoreboard up: the pause is over
        _proj = proj;
        _projIdx = proj.Index;
        _thrownAt = _lastTick = Server.CurrentTime;
        _releaseT = DrillKit.Now();
        _phase = Phase.Flying;
        BounceFrom(_d.Me()?.PlayerPawn.Value?.AbsOrigin);   // Bounce.cs
        if (_d.Me()?.PlayerPawn.Value is { AbsOrigin: { } o } pawn && Current is { } s)
        {
            DriftAt(pawn);
            ThrowPose(pawn, o);   // SelfFlash.cs
            ReleaseAt(s, Up(pawn.AbsVelocity.Z));   // Release.cs; TechSwitch.cs
            if (HeldThrow(s, proj, o.Z) || FaultThrow(s, proj)) return;   // Held.cs: the server held his jump; Placed.cs: his view never held
            if (RefindEarly(s, proj)) return;   // Refind.cs: his view was turned as he let go
            _aim = Bias.Of(s, pawn.EyeAngles.X, pawn.EyeAngles.Y);   // Bias.cs
            TurnStart(s, pawn);   // Turn.cs
            _why = s.Why(new[] { o.X, o.Y, o.Z }, pawn.EyeAngles.X, pawn.EyeAngles.Y, _vz, _jumpMs, _clickName, RangeFix(s, _aim));   // Fragile.cs, LandBox.cs
        }
        _d.Trace($"thrown: {proj.DesignerName} after {_thrownAt - _repStart:0.0}s");
    }

    /// <summary>Self-test: the CS:GO throw from the spot with his recorded velocity. Every other
    /// spot: with a stuck_s set, no first throw (stuck: the next try gets the marks), then a throw
    /// TestOffDeg off in yaw, then exact (up the whole ladder to passed); with a stuck_s set every
    /// fourth spot always goes off (MissesToSkip misses in a row move it on).</summary>
    void TestThrow(Spot s)
    {
        if (_phase != Phase.Ready || _d.Me() is not { } me || me.PlayerPawn.Value is not { } pawn
            || s.Pos is not { Length: 3 } pos || (s.Book ?? s.Ang) is not { Length: 2 } ang) return;
        if (TestIdle)
        {
            _d.Trace("test: idle, no throw (paused)");
            return;
        }
        var k = _tally!.Retesting || _tally.Try == 0 && s.Label.EndsWith(WrongCallTest) || s.Label.EndsWith(EdgeHelp.Test) || s.CentreTest || s.ExactTest || s.Label.EndsWith(CallNudge.Test) || s.Label.EndsWith(LearnStill.Test) || s.Label.EndsWith(Refind.Test) || s.Label.Contains(WrongAim.Test) || s.Label.EndsWith(LiftTest) ? 0 : _tally.Visits % 4;   // a retest (Retest.cs): exact, it lands
        var odd = k % 2 == 1;
        var test = _d.Session?.StuckS != null;
        // a learn-stage spot's first try is on the exact angles: stuck there only puts it back
        var wait = odd && test && s.Stage != "learn" ? 1 : 0;
        if (odd && _tally.Try < wait)
        {
            _d.Trace("test: no throw, stuck");
            return;
        }
        var off = TestHasty(s) || TestRefindMiss(s) || TestMixed(s) || TestBad(s) || odd && (_tally.Try == wait || test && k == 3) ? TestOffDeg : 0f;   // Rush.cs, Refind.cs, WrongAim.cs, BadLineup.cs
        var own = TestJump(s, ref off);   // TechSwitch.cs
        var (src, vel) = Throw.From(pos, ang[0], ang[1] + off, own);
        var proj = Utilities.CreateEntityByName<CBaseCSGrenadeProjectile>(Throw.Projectile(s.Nade));
        if (proj == null)
        {
            _d.Trace("could not create " + Throw.Projectile(s.Nade));
            return;
        }
        // As practice plugins do it (MatchZy): initial values, Teleport with the velocity,
        // spawn, then InitializeSpawnFromWorld (the input that arms a grenade spawned by name).
        proj.InitialPosition.X = src[0]; proj.InitialPosition.Y = src[1]; proj.InitialPosition.Z = src[2];
        proj.InitialVelocity.X = vel[0]; proj.InitialVelocity.Y = vel[1]; proj.InitialVelocity.Z = vel[2];
        proj.Elasticity = 0.33f;
        // Spawned by name it falls at full gravity (a thrown one: 0.4); the actual scale is the one used.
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
        // Timed nades: make sure the fuse is lit (smokes and decoys burst once at rest).
        var fuse = s.Nade switch { "hegrenade" or "flashbang" => 1.5f, "molotov" => 2f, _ => 0f };
        var now = Server.CurrentTime;
        if (fuse > 0 && (proj.DetonateTime <= now || proj.DetonateTime > now + 5f)) proj.DetonateTime = now + fuse;
        _d.Trace($"test throw {s.Nade}{(off != 0 ? $" {off} deg off" : "")}: vel {vel[0]:0},{vel[1]:0},{vel[2]:0}");
        (pawn.EyeAngles.X, pawn.EyeAngles.Y) = (s.Ang![0], s.Ang[1] + (TestBad(s) ? 0f : off) + TestEdgeAim(s));   // the bot aims as it throws (Bias.cs), at his own picture (OwnPic.cs)
        Thrown(proj);
        if (_phase != Phase.Flying) return;   // held (Held.cs)
        if (test && k == 2) TestStray(me, pawn, s);
        AddTimer(0.1f, () =>
        {
            if (_proj != proj) return;   // burst or deleted already
            var v = proj.AbsVelocity;
            _d.Trace($"projectile after 0.1s: at {proj.AbsOrigin}, vel {v.X:0},{v.Y:0},{v.Z:0}, detonate at {proj.DetonateTime - Server.CurrentTime:0.0}s, gravity {proj.GravityScale}/{proj.ActualGravityScale}");
            if (MathF.Abs(v.X) + MathF.Abs(v.Y) + MathF.Abs(v.Z) < 1f)
            {
                _d.Trace("no velocity: teleport it again with the throw velocity");
                proj.Teleport(null, null, new System.Numerics.Vector3(vel[0], vel[1], vel[2]));
            }
        }, TimerFlags.STOP_ON_MAPCHANGE);
    }
}
