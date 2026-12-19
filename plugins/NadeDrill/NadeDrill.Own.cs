// NadeDrill: a burst counts only when it is his own throw's (review 1797593309: spot 31's first
// throw was logged 0.8 u from where spot 30's last smoke burst, him standing in smoke at spot
// 31's start). A smoke, flash, HE or decoy burst is his throw's only by its entity: the event's
// entityid against the projectile's index (kept at the release, as an HE's or a flash's entity
// is gone right after its burst). A fire is his by its owner (the pawn that threw it; none set
// counts as his, as for a projectile's thrower, the drill has one player). Any other burst of
// the same kind in the flight is left alone, the row's "foreign_bursts" says how many.
// Each throw starts with the map cleared (Game.ClearNades); CheckS later nothing must be left
// (the next tick still has a removed smoke, e2e 2026-12-18: its removal takes a few ticks, it
// was gone 0.5 s on): what is, is cleared again and the row's "leftover_smoke" says how many.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Utils;
using CounterStrikeSharp.API.Modules.Timers;
using DrillCore;

namespace NadeDrill;

public sealed partial class NadeDrill
{
    static readonly string[] Left = { "smokegrenade_projectile", "molotov_projectile", "incgrenade_projectile",
                                      "flashbang_projectile", "hegrenade_projectile", "decoy_projectile", "inferno" };

    const float CheckS = 0.5f;   // after a clear: anything still there is left over
    uint? _projIdx;       // his projectile's entity index from the release on
    int _foreign, _left;  // this throw's ignored bursts; what the clear before it left

    void OwnBursts()
    {
        RegisterEventHandler<EventSmokegrenadeDetonate>((e, _) => Burst("smokegrenade", e.Entityid, e.X, e.Y, e.Z));
        SelfFlashLoad();   // SelfFlash.cs
        RegisterEventHandler<EventFlashbangDetonate>((e, _) => Burst("flashbang", e.Entityid, e.X, e.Y, e.Z));
        RegisterEventHandler<EventHegrenadeDetonate>((e, _) => Burst("hegrenade", e.Entityid, e.X, e.Y, e.Z));
        RegisterEventHandler<EventDecoyDetonate>((e, _) => Burst("decoy", e.Entityid, e.X, e.Y, e.Z));
        // the fire's origin is the molotov's burst (DrillCore/Fires.cs: never the inferno_startburn event's x/y/z)
        RegisterListener<Listeners.OnEntitySpawned>(ent =>
        {
            if (ent.DesignerName != "inferno") return;
            var index = ent.Index;
            Server.NextFrame(() =>
            {
                if (Utilities.GetEntityFromIndex<CBaseEntity>((int)index) is not { IsValid: true } fire
                    || fire.DesignerName != "inferno" || fire.AbsOrigin is not { } o) return;
                var owner = fire.OwnerEntity;
                var mine = !owner.IsValid || _d.Me()?.PlayerPawn.Value is not { } pawn || owner.Index == pawn.Index
                           || owner.Index == _projIdx;
                Burst("molotov", mine ? _projIdx ?? 0 : -1, o.X, o.Y, o.Z);
            });
        });
    }

    HookResult Burst(string kind, long entity, float x, float y, float z)
    {
        if (_phase != Phase.Flying || Current is not { } s || (s.Nade == "incgrenade" ? "molotov" : s.Nade) != kind)
            return HookResult.Continue;
        if (entity == _projIdx) { if (kind == "flashbang") FlashEnd(new[] { x, y, z }); else EndThrow(new[] { x, y, z }, "burst"); }
        else
        {
            _foreign++;
            _d.Trace($"a {kind} burst not his throw's (entity {entity}, his {_projIdx}) at {x:0},{y:0},{z:0}: left alone");
        }
        return HookResult.Continue;
    }

    /// <summary>The map cleared for a throw; CheckS later, what is still there is cleared again.</summary>
    void ClearForThrow()
    {
        _projIdx = null;
        _foreign = _left = 0;
        _selfBlind = null;
        if (Game.ClearNades() is > 0 and var gone) _d.Trace($"cleared {gone} grenades/smokes/fires");
        var rep = _rep;
        AddTimer(CheckS, () =>
        {
            if (rep != _rep || _phase != Phase.Ready) return;   // a throw already: never clear his own
            var left = Left.SelectMany(n => Utilities.FindAllEntitiesByDesignerName<CBaseEntity>(n)).Where(e => e.IsValid).ToList();
            _left = left.Count;
            if (_left == 0) return;
            _d.Trace($"leftover_smoke: {_left} grenades/smokes/fires still there after the clear, cleared again: "
                     + string.Join(", ", left.Select(e => $"{e.DesignerName}#{e.Index}")));
            Game.ClearNades();
        }, TimerFlags.STOP_ON_MAPCHANGE);
    }

    /// <summary>Self-test: a smoke of his at his feet as he throws a smoke lineup bursts first (the
    /// smoke from his last throw; its detonate event fired here, a spawned smoke at rest only lies,
    /// "rest"): it must not end the throw.</summary>
    void TestStray(CCSPlayerController me, CCSPlayerPawn pawn, Spot s)
    {
        if (s.Nade != "smokegrenade" || pawn.AbsOrigin is not { } o
            || Utilities.CreateEntityByName<CBaseCSGrenadeProjectile>(Throw.Projectile(s.Nade)) is not { } stray) return;
        stray.Teleport(new Vector(o.X, o.Y, o.Z + 10f), new QAngle(0, 0, 0), new Vector(0, 0, 0));
        stray.DispatchSpawn();
        stray.Thrower.Raw = stray.OriginalThrower.Raw = stray.OwnerEntity.Raw = me.PlayerPawn.Raw;
        var index = (int)stray.Index;
        AddTimer(0.3f, () =>
        {
            if (_phase != Phase.Flying) return;
            _d.Trace($"test: a stray smoke of his (entity {index}) bursts at his feet");
            var e = new EventSmokegrenadeDetonate(true) { Entityid = index, X = o.X, Y = o.Y, Z = o.Z };
            e.Userid = me;
            e.FireEvent(false);
        }, TimerFlags.STOP_ON_MAPCHANGE);
    }
}
