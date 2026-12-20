// PeekReplay: duels lost holding a flash or molly, throw it, then win, idea 1797709033577-0 (round review 1797709033577,
// round 3: "I did not use a flash at all I could have flashed and peek"; 3 of his 12 deaths that match with unused utility).
// The spot's "nades" (coach.peeknades: the grenades he died holding) are given next to the match gun (GiveNades, from
// ResetGun). A spot whose nades hold a flash or a molly is a nade spot (NadeSpot): until the bot first sees him
// (_botSawGt) the gun lock lets him hold a grenade (NadeHold in OnGun); after the throw, or once seen, it applies as before.
// The throw is his projectile appearing (OnEntitySpawned). It is useful when, before the bot's first shot
// (_botShotGt), a flash blinds the bot BlindMinS or more (player_blind) or a molly's fire hurts him. A death on a nade
// spot with nothing thrown is "nade_unused", a loss (Loss, Miss.cs), told "YOU HAD FLASH: use one before he sees you". A
// win there counts only after a useful throw (NadeClean; Recent.cs's 2 of the last 3 reps then clears it), else
// "WON, no FLASH first: not counted". From the throw to the gun in his hands is "throw_rearm_s" (Gun.cs's "rearm_s" is
// the lock's put-back already); over RifleUpS a won or lost rep's result line says "RIFLE UP after the throw".
// Every row: "nade_spot", "nades", "nade_used", "nade_kind", "nade_t" (throw, s into the rep), "nade_land" (where it
// burst), "nade_useful", "blind_s" (null: no flash thrown), "throw_to_contact_s" (throw to the bot first seeing him),
// "throw_rearm_s". Self-test: once a rep ended stayed_after_miss (Miss.cs), the next rep staged for nothing else
// is a nade spot with a flashbang: TestThrowS in, a flash bursts in front of the bot's eyes, his, until a rep had a
// useful one; its row says "test_nade" (coach.peeknadeuse).
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Core.Attributes.Registration;
using CounterStrikeSharp.API.Modules.Utils;
using DrillCore;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    const string NadeUnused = "nade_unused";
    const float BlindMinS = 1f;      // a flash that blinds the bot this long is useful
    const float RifleUpS = 0.8f;     // throw to the gun in hand, longer: "RIFLE UP after the throw"
    const float TestThrowS = 0.3f;   // self-test: the flash this long into the staged rep
    static readonly string[] DuelNades = { "weapon_flashbang", "weapon_molotov", "weapon_incgrenade" };
    static readonly string[] Fire = { "inferno", "molotov", "incgrenade" };

    float? _nadeRep;               // the rep (its _repStart) the fields below are for
    float? _thrownGt, _usefulGt, _rifleGt;
    string? _nadeKind;
    float[]? _nadeLand;
    double? _blindS;
    bool _testNade, _testNaded;    // self-test: this rep is the staged nade rep; a rep had a useful throw

    void SyncNades()
    {
        if (_nadeRep == _repStart) return;
        SyncMiss();
        _nadeRep = _repStart;
        _thrownGt = _usefulGt = _rifleGt = null;
        _nadeKind = null;
        _nadeLand = null;
        _blindS = null;
        _testNade = _d.Test && !TestAfk && !_testPush && !_testSpray && !_testSwap && !_testFollow && !_testExpose && !_testBurst && !_testMiss && _testStayed && !_testNaded;
    }

    /// <summary>The rep is a nade spot: he died holding a flash or a molly (the self-test: its staged rep only).</summary>
    bool NadeSpot(Spot s)
    {
        SyncNades();
        return _d.Test ? _testNade : s.Nades.Any(SpotNade);
    }

    /// <summary>A win counts: no nade spot, or a useful throw before his first shot.</summary>
    bool NadeClean => (Current is not { } s || !NadeSpot(s) || UtilFirst) && PrepClean;  // UtilFirst.cs, Prep.cs

    /// <summary>ResetGun (after the other staged reps are picked): his grenades next to the gun.</summary>
    void GiveNades(CCSPlayerController? me)
    {
        if (me == null || Current is not { } s) return;
        foreach (var n in s.Nades) me.GiveNamedItem(n);
        TestSmoke();  // self-test: the staged smoke rep (PeekReplay.Angle.cs)
        if (!NadeSpot(s) || !_d.Test || TestDry) return;  // TestDry: Prep.cs
        var rep = _repStart;
        AddTimer(TestThrowS, () => { if (_nadeRep == rep && _phase is (Phase.Replay or Phase.Fight)) TestFlash(); });
    }

    /// <summary>OnGun: measures throw to gun; true while he may hold a grenade (a nade spot, not seen yet, none thrown).</summary>
    bool NadeHold(CCSPlayerController me, Spot s, float now)
    {
        var held = NadeOut(me, now);  // PeekReplay.NadeFight.cs
        if (SameGun(held, s.Me.Weapon))
        {
            if (_thrownGt != null) _rifleGt ??= now;
            return false;
        }
        if (!NadeSpot(s) || _botSawGt != null || _thrownGt != null || !NoGun.Skip(1).Take(3).Any(held.Contains) || NadeCapped(now)) return false;
        _offSince = null;
        return true;
    }

    void Thrown(string kind, float now)
    {
        SyncNades();
        UtilThrown(kind, now);  // every grenade he throws (PeekReplay.Angle.cs)
        if (_thrownGt != null) return;
        _thrownGt = now;
        _nadeKind = kind;
        _d.Trace($"thrown: {kind} {now - _repStart:0.00} s into the rep");
    }

    bool Live => _phase is (Phase.Replay or Phase.Fight);

    /// <summary>Before the bot's first shot: a useful throw.</summary>
    void Useful(float now, string why)
    {
        if (_botShotGt is { } b && b < now) return;
        _usefulGt ??= now;
        _testNaded |= _testNade;
        _d.Trace("useful throw: " + why);
    }

    [ListenerHandler<Listeners.OnEntitySpawned>]
    public void NadeSpawned(CEntityInstance ent)
    {
        Fires.OnSpawned(ent, (x, y, z) => { if (Live && _thrownGt != null) _nadeLand ??= new[] { x, y, z }; });
        if (!Live || !ent.DesignerName.EndsWith("_projectile")) return;
        var proj = new CBaseCSGrenadeProjectile(ent.Handle);
        Server.NextFrame(() =>
        {
            if (Live && proj.IsValid && _d.Me()?.PlayerPawn.Value is { } pawn && proj.Thrower.IsValid && proj.Thrower.Index == pawn.Index)
                Thrown(proj.DesignerName.Replace("_projectile", ""), Server.CurrentTime);
        });
    }

    HookResult Land(float x, float y, float z)
    {
        if (Live && _thrownGt != null) _nadeLand ??= new[] { x, y, z };
        return HookResult.Continue;
    }

    [GameEventHandler]
    public HookResult NadeFlash(EventFlashbangDetonate e, GameEventInfo info) => _d.IsMe(e.Userid) ? Land(e.X, e.Y, e.Z) : HookResult.Continue;

    [GameEventHandler]
    public HookResult NadeHe(EventHegrenadeDetonate e, GameEventInfo info) => _d.IsMe(e.Userid) ? Land(e.X, e.Y, e.Z) : HookResult.Continue;

    [GameEventHandler]
    public HookResult NadeSmoke(EventSmokegrenadeDetonate e, GameEventInfo info) => _d.IsMe(e.Userid) ? Land(e.X, e.Y, e.Z) : HookResult.Continue;

    [GameEventHandler]
    public HookResult NadeBlind(EventPlayerBlind e, GameEventInfo info)
    {
        if (!Live || !_d.IsMe(e.Attacker) || !_d.IsBot(e.Userid)) return HookResult.Continue;
        SyncNades();
        _blindS = Math.Max(_blindS ?? 0, Math.Round(e.BlindDuration, 2));
        if (e.BlindDuration >= BlindMinS) Useful(Server.CurrentTime, $"bot blind {e.BlindDuration:0.0} s");
        return HookResult.Continue;
    }

    [GameEventHandler]
    public HookResult NadeHurt(EventPlayerHurt e, GameEventInfo info)
    {
        if (Live && _d.IsMe(e.Attacker) && _d.IsBot(e.Userid) && Fire.Contains(e.Weapon)) Useful(Server.CurrentTime, $"fire hurt the bot {e.DmgHealth}");
        return HookResult.Continue;
    }

    /// <summary>He died (Lost): on a nade spot with nothing thrown, nade_unused.</summary>
    bool Unthrown => Current is { } s && NadeSpot(s) && _thrownGt == null;

    double? ThrowRearmS => _thrownGt is { } t && _rifleGt is { } r ? Math.Round(r - t, 2) : null;

    /// <summary>Told: the result line's word for nade_unused, a dry win, or a slow rifle after the throw (null: Told's own).</summary>
    string? NadeTold(string result) => FightTold(result)  // NadeFight.cs
        ?? (result == "won" && !NadeClean ? $"WON, no {Had()} first: not counted"
        : result is "won" or "lost" && ThrowRearmS > RifleUpS ? $"RIFLE UP after the throw: {ThrowRearmS:0.0} s" : null);

    /// <summary>The row's nade fields (in GunRow).</summary>
    void NadeRow(Dictionary<string, object?> row)
    {
        var spot = Current is { } s && NadeSpot(s);
        row["nade_spot"] = spot;
        row["nades"] = _d.Test && _testNade ? new List<string> { "weapon_flashbang" } : Current?.Nades;
        row["nade_used"] = _thrownGt != null;
        row["nade_kind"] = _nadeKind;
        row["nade_t"] = RepT(_thrownGt);
        row["nade_land"] = _nadeLand?.Select(v => Math.Round(v, 1)).ToArray();
        row["nade_useful"] = _usefulGt != null;
        row["blind_s"] = _blindS;
        row["throw_to_contact_s"] = _thrownGt is { } t && _botSawGt is { } c ? Math.Round(c - t, 2) : null;
        row["throw_rearm_s"] = ThrowRearmS;
        PrepRow(row, Server.CurrentTime);  // PeekReplay.Prep.cs
        FightRow(row);  // PeekReplay.NadeFight.cs
        UtilRow(row);  // PeekReplay.UtilFirst.cs
        if (_d.Test) row["test_nade"] = _testNade;
    }

    /// <summary>Self-test: his flash bursts in front of the bot's eyes (no bot throws on cue).</summary>
    void TestFlash()
    {
        if (_d.Me() is not { PlayerPawn.Value: { } pawn } me || _d.Bot()?.PlayerPawn.Value is not { AbsOrigin: { } o } bp) return;
        var yaw = bp.EyeAngles.Y * MathF.PI / 180f;
        var at = new Vector(o.X + 40f * MathF.Cos(yaw), o.Y + 40f * MathF.Sin(yaw), o.Z + 60f);
        var proj = Utilities.CreateEntityByName<CBaseCSGrenadeProjectile>("flashbang_projectile");
        if (proj == null) { _d.Trace("could not create flashbang_projectile"); return; }
        proj.InitialPosition.X = at.X; proj.InitialPosition.Y = at.Y; proj.InitialPosition.Z = at.Z;
        proj.IsLive = false;
        proj.Teleport(at, new QAngle(0, 0, 0), new Vector(0, 0, 0));
        proj.DispatchSpawn();
        proj.AcceptInput("InitializeSpawnFromWorld", pawn, pawn);
        proj.TeamNum = pawn.TeamNum;
        proj.Thrower.Raw = proj.OriginalThrower.Raw = proj.OwnerEntity.Raw = me.PlayerPawn.Raw;
        proj.DetonateTime = Server.CurrentTime + 0.2f;
        Thrown("flashbang", Server.CurrentTime);
        _d.Trace($"test flash at {at.X:0},{at.Y:0},{at.Z:0}, in front of the bot");
    }
}
