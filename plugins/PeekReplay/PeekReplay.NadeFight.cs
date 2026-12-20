// PeekReplay: replay deaths with the grenades he died holding, no grenade in the fight, idea 1797709033579-0 (round
// reviews of rounds 5, 9, 18, 19, 20: grenades he never threw; round 20: he peeked with the HE in his hand), on idea
// 1797709033577-0's PeekReplay.Nades.cs (the grenades given at Place, a grenade out until the bot sees him, the throw
// logged as nade_used/nade_kind/nade_t/blind_s) and idea 1797709033594-0's Prep (Prep.cs).
// - Nade spots: a death holding an HE is one too (SpotNade), not only a flash or a molly.
// - Before he's seen, a grenade out NadeCapS in a row puts the gun lock back on (NadeOut, NadeHold).
// - Seen with a grenade in his hand (after a throw: SwitchS later, the rifle coming up) ends the rep
//   "peeked_with_nade", a loss (Loss, Miss.cs), told "PEEKED WITH THE HE: rifle out before he sees you".
// - An HE or a molly bursting within NearBotU of the bot, thrown before the bot saw him and before his first shot,
//   is a useful throw (Useful: a flash's 1 s blind or the fire hurting him already are), so it can clear the spot.
//   The molly making the bot leave his spot is left out: the leash keeps him at the duel (Leash.cs, kuhy 2026-12-18).
// - The result line (Told, no new line): nade_unused is "YOU HAD MOLLY, HE: use one before he sees you".
// Every row: "burst_dist" (his nearest HE or fire burst to the bot, u; null: none). Self-test: once the nade and the
// two-bot reps are done, the next rep staged for nothing else counts him as holding a grenade, so the bot's first
// sight of him ends it peeked_with_nade ("test_fight", coach.peeknadefight).
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Core.Attributes.Registration;
using DrillCore;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    const string PeekedWithNade = "peeked_with_nade";
    const float SwitchS = 0.5f;      // after his throw, a grenade still in hand this long is no longer the throw
    const float NadeCapS = 2f;       // before he's seen, a grenade out this long in a row: the gun lock again
    const float NearBotU = 300f;     // an HE or a molly bursting this close to the bot is useful
    static readonly string[] HandNades = { "grenade", "flashbang", "molotov" };  // Held's names (NoGun's)

    float? _fightRep, _nadeOutGt;    // the rep the fields are for; a grenade in his hand since
    double? _burstDist;
    bool _testFight, _testFought;
    string _lastHeld = "";           // the grenade he peeked with

    void SyncFight()
    {
        if (_fightRep == _repStart) return;
        SyncNades();
        _fightRep = _repStart;
        _nadeOutGt = null;
        _burstDist = null;
        _testFight = _d.Test && !TestAfk && !_testPush && !_testSpray && !_testSwap && !_testFollow && !_testExpose && !_testBurst && !_testMiss && !_testNade && _testOthered && !_testFought;
    }

    /// <summary>NadeSpot: he died holding a flash, a molly, an HE or a smoke.</summary>
    static bool SpotNade(string n) => DuelNades.Contains(n) || n is "weapon_hegrenade" or "weapon_smokegrenade";  // smoke: Angle.cs

    static bool InHand(string held) => HandNades.Any(held.Contains);

    /// <summary>NadeHold: the weapon in his hands, timing a grenade out.</summary>
    string NadeOut(CCSPlayerController me, float now)
    {
        SyncFight();
        var held = Held(me);
        if (InHand(held)) _nadeOutGt ??= now;
        else _nadeOutGt = null;
        return held;
    }

    /// <summary>NadeHold: a grenade out NadeCapS in a row before he's seen, the lock applies again.</summary>
    bool NadeCapped(float now) => _nadeOutGt is { } o && now - o > NadeCapS;

    /// <summary>Every tick of a rep (after Stayed, Prepping): true if it ended peeked_with_nade.</summary>
    bool NadeFight(CCSPlayerController me, float now)
    {
        SyncFight();
        var held = _testFight ? "weapon_hegrenade" : Held(me);
        if (!InHand(held) || _botSawGt == null || _thrownGt is { } t && now - t <= SwitchS) return false;
        _testFought |= _testFight;
        _lastHeld = held;
        _d.Trace($"peeked with {held} in hand: {now - _botSawGt:0.00} s after the bot saw him");
        EndRep(PeekedWithNade);
        return true;
    }

    /// <summary>His HE or fire burst at x,y,z: its distance to the bot, useful if near and before the fight.</summary>
    void Near(float x, float y, float z)
    {
        if (!Live || _thrownGt is not { } t || _d.Bot()?.PlayerPawn.Value is not { AbsOrigin: { } b }) return;
        SyncFight();
        var d = Math.Round(MathF.Sqrt((x - b.X) * (x - b.X) + (y - b.Y) * (y - b.Y) + (z - b.Z) * (z - b.Z)), 1);
        _burstDist = Math.Min(_burstDist ?? double.MaxValue, d);
        if (d > NearBotU || _botSawGt < t || _shotGt < t) return;
        Useful(t, $"burst {d:0} u from the bot");
    }

    [ListenerHandler<Listeners.OnEntitySpawned>]
    public void FightSpawned(CEntityInstance ent) => Fires.OnSpawned(ent, Near);

    [GameEventHandler]
    public HookResult FightHe(EventHegrenadeDetonate e, GameEventInfo info)
    {
        if (_d.IsMe(e.Userid)) Near(e.X, e.Y, e.Z);
        return HookResult.Continue;
    }

    static string NadeWord(string n) => n.Replace("weapon_", "") switch
    {
        "flashbang" => "FLASH", "hegrenade" => "HE", "smokegrenade" => "SMOKE", "molotov" or "incgrenade" => "MOLLY", var o => o.ToUpperInvariant(),
    };

    /// <summary>The spot's grenades, "SMOKE, MOLLY, FLASH, HE" (the staged nade rep: a flash).</summary>
    string Had() => string.Join(", ", (_d.Test ? new List<string> { "weapon_flashbang" } : Current?.Nades ?? new()).Select(NadeWord).Distinct());

    /// <summary>NadeTold: nade_unused's and peeked_with_nade's result line (null: the others').</summary>
    string? FightTold(string result) => result == NadeUnused ? $"YOU HAD {Had()}: use one before he sees you"
        : result == PeekedWithNade ? $"PEEKED WITH THE {NadeWord(_lastHeld)}: rifle out before he sees you" : null;

    /// <summary>The row's fight fields (NadeRow).</summary>
    void FightRow(Dictionary<string, object?> row)
    {
        SyncFight();
        row["burst_dist"] = _burstDist;
        AngleRow(row);  // PeekReplay.Angle.cs
        if (_d.Test) row["test_fight"] = _testFight;
    }
}
