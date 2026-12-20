// PeekReplay: a util-first win, idea 1797709033582-0 (round review 1797709033582, round 6: he died in Connector with
// the HE unthrown; round 9: "I had molly and HE but completely disregarded them"; round 20: he peeked holding an HE;
// 3 of his 12 deaths that match with utility in hand). On 577's nade spots (Nades.cs: the grenades given at Place, the
// gun lock waiting while one is out, a useful throw) and 579's (NadeFight.cs: an HE or a molly within NearBotU of the
// bot is useful; the idea's 600 u from the killer's path is that radius).
// - Util first (UtilFirst): a useful throw, thrown before his first shot. Only such a win clears a nade spot
//   (NadeClean): a flash that blinds the bot after he opened fire is useful (577) but no longer clears it.
// - The result line (Told, no new line): a win otherwise told "WON, head first" or "WON, one shot" is
//   "WON, used your FLASH first". A dry one is 579's "WON, no HE first: not counted" (the idea's "still in your pocket").
// Every row: "util_first" (a nade spot's util-first throw), "nade_land_dist" (his first grenade's burst to the bot, u;
// null: none burst). The throw itself is 577's "nade_used"/"nade_kind"/"nade_t"/"nade_land" (coach.peekutilfirst).
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Core.Attributes.Registration;
using DrillCore;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    float? _utilRep;                 // the rep _landDist is for
    double? _landDist;

    void SyncUtil()
    {
        if (_utilRep == _repStart) return;
        SyncNades();
        _utilRep = _repStart;
        _landDist = null;
    }

    /// <summary>A useful throw (Useful, Nades.cs) made before his first shot.</summary>
    bool UtilFirst => _usefulGt != null && _thrownGt is { } t && !(_shotGt < t);

    /// <summary>From x,y,z to the bot's feet, u (null: no bot).</summary>
    double? BotDist(float x, float y, float z) => _d.Bot()?.PlayerPawn.Value is { AbsOrigin: { } b }
        ? Math.Round(MathF.Sqrt((x - b.X) * (x - b.X) + (y - b.Y) * (y - b.Y) + (z - b.Z) * (z - b.Z)), 1) : null;

    /// <summary>His grenade burst at x,y,z: the first one's distance to the bot (as Land's nade_land, Nades.cs).</summary>
    void Landed(float x, float y, float z)
    {
        SyncUtil();
        if (Live && _thrownGt != null) _landDist ??= BotDist(x, y, z);
    }

    HookResult Landed(CCSPlayerController? who, float x, float y, float z)
    {
        if (_d.IsMe(who)) Landed(x, y, z);
        return HookResult.Continue;
    }

    [ListenerHandler<Listeners.OnEntitySpawned>]
    public void UtilSpawned(CEntityInstance ent) => Fires.OnSpawned(ent, Landed);

    [GameEventHandler]
    public HookResult UtilFlash(EventFlashbangDetonate e, GameEventInfo info) => Landed(e.Userid, e.X, e.Y, e.Z);

    [GameEventHandler]
    public HookResult UtilHe(EventHegrenadeDetonate e, GameEventInfo info) => Landed(e.Userid, e.X, e.Y, e.Z);

    [GameEventHandler]
    public HookResult UtilSmoke(EventSmokegrenadeDetonate e, GameEventInfo info) => Landed(e.Userid, e.X, e.Y, e.Z);

    /// <summary>Told (after PrepTold, NadeTold, OtherTold): a win that would say head first or one shot, util first.</summary>
    string? UtilTold(string result, bool? head, bool oneShot) => result == "won" && !Swapped && (head == true || oneShot)
        && Current is { } s && NadeSpot(s) && UtilFirst && _nadeKind is { } k ? $"WON, used your {NadeWord(k)} first" : null;

    /// <summary>The row's util-first fields (GunRow).</summary>
    void UtilRow(Dictionary<string, object?> row)
    {
        SyncUtil();
        row["util_first"] = Current is { } s && NadeSpot(s) && UtilFirst;
        row["nade_land_dist"] = _landDist;
    }
}
