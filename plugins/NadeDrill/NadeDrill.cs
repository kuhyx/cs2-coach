// NadeDrill: the lineups you threw in your matches, thrown from memory, on a local server.
//
// The coach writes csgo/nadedrill/session.json (coach.nadedrill: map, spots, tries, laps).
// Each spot: you stand where you threw from in the match, level, facing where it burst,
// with that nade. The aim is yours to find. The plugin reads where it bursts (the
// detonate events; a molotov's fire start) and how far that is from the match burst. The
// first throw at a spot counts; F8 (css_nade_show) puts your view on the exact angles and
// that throw does not count. F6 (css_nade_again) re-places you, F7 (css_nade_next) skips.
//
// The throw is the projectile appearing (OnEntitySpawned), not weapon_fire: a grenade's
// weapon_fire may come at the pin pull. Self-test: no bot can aim a lineup, so the plugin
// spawns the projectile for the bot (CS:GO's throw formula, Model.cs Throw). The first
// throw of every other spot goes 20 degrees off, the retry is exact: one lands, one misses.
// A projectile that never bursts (a smoke spawned by name may not) is read where it rests.
//
// One JSON line per throw in csgo/nadedrill/results.jsonl; coach.nadedrill scores it.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Timers;
using CounterStrikeSharp.API.Modules.Utils;
using DrillCore;

namespace NadeDrill;

public sealed class NadeDrill : BasePlugin
{
    public override string ModuleName => "NadeDrill";
    public override string ModuleVersion => "1.0.0";
    public override string ModuleAuthor => "cs2-coach";
    public override string ModuleDescription => "Your match lineups from memory: where each nade bursts";

    const float PauseS = 2.5f;
    const float FlyMaxS = 15f;      // no burst by then: read where it is
    const float RestS = 2f;         // a smoke at rest this long with no burst: read where it rests
    const float GoneS = 0.5f;       // the projectile went with no burst event this long after
    const float TestThrowS = 1f;    // self-test: the plugin throws this long after the bot is placed
    const float TestOffDeg = 20f;

    enum Phase { Idle, Ready, Flying, Pause, Done }

    Drill<Session> _d = null!;
    Tally? _tally;
    Phase _phase = Phase.Idle;
    float _repStart, _thrownAt, _restFor, _lastTick;
    float? _goneAt;
    float[]? _lastPos;
    CBaseCSGrenadeProjectile? _proj;
    bool _shown, _pendingStart;

    public override void Unload(bool hotReload) => Marks.Clear();  // a reload: Marks.cs

    public override void Load(bool hotReload)
    {
        _d = new Drill<Session>(this)
        {
            DrillCommands = new[] { "bot_kick", "bot_quota 0", "bot_quota_mode normal", "bot_chatter off", "bot_stop 1",
                                    "sv_infinite_ammo 0", "ammo_grenade_limit_total 5" },
            TestBots = new[] { "bot_add_ct" },
            NoSession = "NadeDrill: no lineup session for this map (start the drill from the coach)",
            OnSession = _ =>
            {
                _tally = _d.Session is { } s ? new Tally(s.Spots.Count, s.Tries) : null;
                if (_tally != null && _d.Kept<Tally.Saved>() is { } k) _tally.Load(k);
                _phase = Phase.Idle;
                _proj = null;
            },
            State = () => _tally?.Save(),
            Begin = StartRep,
            HudBody = HudBody,
        };
        RegisterListener<Listeners.OnTick>(OnTick);
        RegisterListener<Listeners.OnEntitySpawned>(OnSpawned);
        // A deleted projectile's memory is gone: drop it here, never ask it IsValid later.
        RegisterListener<Listeners.OnEntityDeleted>(ent =>
        {
            if (_proj != null && ent.Handle == _proj.Handle)
            {
                _proj = null;
                _goneAt ??= Server.CurrentTime;
            }
        });
        RegisterEventHandler<EventSmokegrenadeDetonate>((e, _) => Burst("smokegrenade", e.X, e.Y, e.Z));
        RegisterEventHandler<EventFlashbangDetonate>((e, _) => Burst("flashbang", e.X, e.Y, e.Z));
        RegisterEventHandler<EventHegrenadeDetonate>((e, _) => Burst("hegrenade", e.X, e.Y, e.Z));
        RegisterListener<Listeners.OnEntitySpawned>(ent => Fires.OnSpawned(ent, (x, y, z) => Burst("molotov", x, y, z)));
        RegisterEventHandler<EventDecoyDetonate>((e, _) => Burst("decoy", e.X, e.Y, e.Z));
        AddCommand("css_nade_again", "NadeDrill: this spot again", (p, _) => Restart(skip: false));
        AddCommand("css_nade_next", "NadeDrill: next spot", (p, _) => Restart(skip: true));
        AddCommand("css_nade_show", "NadeDrill: the exact angles (this throw does not count)", (p, _) => ShowAngles());
        _d.Load(hotReload);
    }

    Spot? Current => _d.Session is { Spots.Count: > 0 } s && _tally != null ? s.Spots[_tally.Current] : null;

    // ---- a throw

    void StartRep()
    {
        _pendingStart = false;
        if (_phase == Phase.Done || Current is not { } s || _d.Session is not { } session) return;
        var me = _d.Me();
        _d.Trace($"start throw: spot {_tally!.Current + 1} try {_tally.Try + 1}, me {me?.PlayerName}/{me?.Team}");
        if (me == null) return;
        if (me.Team != CsTeam.CounterTerrorist) me.ChangeTeam(CsTeam.CounterTerrorist);
        if (!me.PawnIsAlive)
        {
            me.Respawn();
            Later(0.3f);
            return;
        }
        _shown = session.ShowAngles;
        var start = s.Start(_shown);
        Game.Equip(me, start);
        Game.Place(me, start);   // no pos (a practice lineup): he walks there
        _repStart = _lastTick = Server.CurrentTime;
        _proj = null;
        _lastPos = null;
        _goneAt = null;
        _restFor = 0;
        _d.Started ??= DrillKit.Now();
        _phase = Phase.Ready;
        _d.Flash(_tally.Try == 0 && !_shown ? "First throw: this one counts" : "Throw again", 2f);
        AddTimer(0.1f, () => { if (me.IsValid) me.ExecuteClientCommandFromServer($"use {s.Weapon}"); });
        if (_d.Test) AddTimer(TestThrowS, () => TestThrow(s), TimerFlags.STOP_ON_MAPCHANGE);
    }

    void Later(float s)
    {
        if (_pendingStart) return;
        _pendingStart = true;
        AddTimer(s, StartRep, TimerFlags.STOP_ON_MAPCHANGE);
    }

    void ShowAngles()
    {
        if (_phase != Phase.Ready || Current is not { Pos: not null, Ang: not null } s || _d.Me() is not { } me) return;
        Game.Place(me, s.Start(exact: true));
        _shown = true;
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
        _proj = proj;
        _thrownAt = _lastTick = Server.CurrentTime;
        _phase = Phase.Flying;
        _d.Trace($"thrown: {proj.DesignerName} after {_thrownAt - _repStart:0.0}s");
    }

    /// <summary>Self-test: the CS:GO throw from the spot with his recorded velocity; the first
    /// throw of every other spot TestOffDeg off in yaw.</summary>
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
        Thrown(proj);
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

    HookResult Burst(string kind, float x, float y, float z)
    {
        if (_phase == Phase.Flying && Current is { } s && (s.Nade == "incgrenade" ? "molotov" : s.Nade) == kind)
            EndThrow(new[] { x, y, z }, "burst");
        return HookResult.Continue;
    }

    void OnTick()
    {
        if (_phase is Phase.Ready && _d.TimeUp())
        {
            Finish("timeup");
            return;
        }
        if (_phase != Phase.Flying || Current is not { } s) return;
        var now = Server.CurrentTime;
        var dt = now - _lastTick;
        _lastTick = now;
        if (_proj is { } p && p.AbsOrigin is { } o)
        {
            _lastPos = new[] { o.X, o.Y, o.Z };
            var v = p.AbsVelocity;
            _restFor = v.X * v.X + v.Y * v.Y + v.Z * v.Z < 25f ? _restFor + dt : 0f;
            if (s.Nade == "smokegrenade" && _restFor >= RestS)
            {
                _d.Trace("the smoke rests with no burst: read where it lies");
                p.Remove();
                EndThrow(_lastPos, "rest");
                return;
            }
        }
        if (_goneAt is { } g && now - g >= GoneS) EndThrow(_lastPos, "gone");
        else if (now - _thrownAt > FlyMaxS) EndThrow(_lastPos, "timeout");
    }

    void EndThrow(float[]? land, string how)
    {
        if (_d.Session is not { } session || _tally == null || Current is not { } s) return;
        float? dist = land != null ? Throw.Dist(land, s.Land) : null;
        var landed = dist is { } d && d <= s.Radius;
        var first = _tally.Try == 0;
        _d.Row(new Dictionary<string, object?>
        {
            ["spot"] = _tally.Current + 1, ["label"] = s.Label, ["nade"] = s.Nade, ["first"] = first, ["shown"] = _shown,
            ["land"] = land?.Select(c => Math.Round(c, 1)).ToArray(), ["dist"] = dist is { } x ? Math.Round(x, 1) : null,
            ["landed"] = landed, ["result"] = landed ? "landed" : "missed", ["how"] = how,
            ["secs"] = Math.Round(_thrownAt - _repStart, 2),
        });
        _tally.Record(first && !_shown, landed);
        _d.Trace($"throw end ({how}): {(landed ? "landed" : "missed")}, {dist:0} units off");
        _d.Flash((landed ? "LANDED" : "MISSED") + (dist is { } y ? $" · {y:0} units from the match burst" : " · no burst found")
                 + (_shown ? " (shown: does not count)" : ""), PauseS);
        _proj = null;
        if (_d.TimeUp() || _tally.Done(session.Laps))
        {
            Finish(_d.TimeUp() ? "timeup" : "complete");
            return;
        }
        _phase = Phase.Pause;
        Later(PauseS);
    }

    void Restart(bool skip)
    {
        if (_phase is Phase.Done or Phase.Idle || _tally == null || _d.Session is not { } session) return;
        if (skip) _tally.Skip();
        if (_tally.Done(session.Laps))
        {
            Finish("complete");
            return;
        }
        _proj = null;
        _phase = Phase.Pause;
        Later(0.2f);
    }

    void Finish(string why)
    {
        _phase = Phase.Done;
        if (_d.Session is not { } s || _tally == null) return;
        _d.Row(new Dictionary<string, object?> { ["event"] = why, ["throws"] = _tally.Throws, ["spots"] = s.Spots.Count });
    }

    string HudBody()
    {
        if (_tally == null || Current is not { } s) return "NadeDrill: no lineups on this map yet";
        if (_phase == Phase.Done) return $"Session over · {_tally.Footer(0)}";
        var hint = _phase == Phase.Flying ? "in the air..." : s.Pos == null ? "walk to the spot and throw" : "F8: exact angles (does not count)";
        return _tally.Line(s) + "\n" + hint + "\n" + _tally.Footer(_d.SecondsLeft());
    }
}
