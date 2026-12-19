// PeekReplay: the rep is the match's gun, idea 1797597201-4 (review 1797597201: at t=95.9, on spot 2's AWP rep
// that ended timeout_missed, 4 shots and no hit, he had the knife out; a duel he runs from with the knife
// trains nothing). Place gives him the knife and the spot's gun (s.Me.Weapon) and `use`s it 0.1 s in. Each tick
// of the rep (the replay and the fight) his held weapon is read: off that gun (the knife, nothing, anything
// else) for more than OffGunS, he is put back on it, `use <gun>`, or the gun given again when he no longer
// has it (dropped), at most every OffGunS. The flash (the result line) says "Keep the AWP up: re-scope,
// don't run" ("Keep the AK up: don't run" for a gun with no scope). Such a rep is "swapped": its win is no
// counted win (Progress.Record clean false: it clears no spot and rests none, coach.peekpool), told
// "WON, off the gun: not counted". Every row: "swapped", "rearms" (times he was put back), "off_gun" (what
// he held the first time, else null), "rearm_s" (from the first put-back to the gun in his hands; null: never).
// DesignerName can't tell some match guns apart (an M4A1-S, USP-S, CZ or R8 may read m4a1, hkp2000, p250 or
// deagle): those pairs are the same gun here. A spot whose gun is a knife or a grenade is left alone.
// Self-test: once the pistol rep is done (PeekReplay.Pistol.cs), the next rep staged for nothing else takes the
// gun from the bot playing me TestSwapS in (a bot takes no `use`; as his G would), until a rep was swapped;
// its row says "test_swap" (coach.peekgun).
using CounterStrikeSharp.API.Core;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    const float OffGunS = 0.4f;    // off the gun longer than this: put back on it
    const float TestSwapS = 0.5f;  // self-test: the gun is taken this long into the swap rep

    static readonly Dictionary<string, string> SameAs = new()
    {
        ["m4a1_silencer"] = "m4a1", ["usp_silencer"] = "hkp2000", ["cz75a"] = "p250", ["revolver"] = "deagle",
    };
    static readonly Dictionary<string, string> RifleNames = new()
    {
        ["awp"] = "AWP", ["ak47"] = "AK", ["m4a1_silencer"] = "M4A1-S", ["m4a1"] = "M4A4", ["ssg08"] = "Scout",
        ["galilar"] = "Galil", ["famas"] = "FAMAS", ["sg556"] = "SG", ["aug"] = "AUG", ["mp9"] = "MP9", ["mac10"] = "MAC-10",
    };
    static readonly string[] Scoped = { "awp", "ssg08", "scar20", "g3sg1", "sg556", "aug" };
    static readonly string[] NoGun = { "knife", "grenade", "flashbang", "molotov", "decoy", "c4" };

    float? _offSince;     // off the gun since (game time)
    float _reArmAt;       // the next put-back, no sooner
    float? _swapAt;       // the first put-back of the rep
    int _rearms;
    string? _offGun;
    double? _rearmS;
    bool _testSwap;       // self-test: this rep takes the gun from the bot playing me
    bool _testTaken;      // self-test: and it was taken
    bool _testSwapped;    // self-test: a rep whose gun was taken was swapped

    bool Swapped => _rearms > 0;

    /// <summary>A new rep (Place, after ResetStop and ResetSpray: the staged reps): on the gun, none taken.
    /// Then the follow-up's (PeekReplay.Follow.cs), staged after this one.</summary>
    void ResetGun(CCSPlayerController bot)
    {
        _offSince = _swapAt = null;
        _reArmAt = 0;
        _rearms = 0;
        _offGun = null;
        _rearmS = null;
        _testTaken = false;
        _testSwap = _d.Test && !TestAfk && !_testPush && !_testSpray && _testSpammed && !_testSwapped;
        ResetFollow(bot);
        GiveNades(_d.Me());  // PeekReplay.Nades.cs
    }

    static string Bare(string weapon)
    {
        var g = weapon.Replace("weapon_", "");
        return SameAs.GetValueOrDefault(g, g);
    }

    /// <summary>The held weapon is the rep's gun (DesignerName's aliases taken as the same gun).</summary>
    public static bool SameGun(string held, string gun) => Bare(held) == Bare(gun);

    /// <summary>The gun's name on the HUD (AK, AWP, USP, ...).</summary>
    public static string GunTitle(string weapon)
    {
        var g = weapon.Replace("weapon_", "");
        return RifleNames.GetValueOrDefault(g) ?? GunNames.GetValueOrDefault(g, g.ToUpperInvariant());
    }

    /// <summary>The flash when he is put back on the gun.</summary>
    public static string KeepUp(string weapon) =>
        $"Keep the {GunTitle(weapon)} up: {(Scoped.Contains(weapon.Replace("weapon_", "")) ? "re-scope, " : "")}don't run";

    static string Held(CCSPlayerController me) =>
        me.PlayerPawn.Value?.WeaponServices?.ActiveWeapon.Value is { IsValid: true } w ? w.DesignerName : "none";

    /// <summary>Every tick of a rep: his gun in his hands, else put back on it after OffGunS.</summary>
    void OnGun(CCSPlayerController me, Spot s, float now)
    {
        var gun = s.Me.Weapon;
        if (NoGun.Any(gun.Contains)) return;
        if (_testSwap && !_testTaken && now - _repStart >= TestSwapS) TestTake(me, gun);
        if (NadeHold(me, s, now)) return;  // a grenade out before the bot saw him (PeekReplay.Nades.cs)
        var held = Held(me);
        if (SameGun(held, gun))
        {
            if (_swapAt is { } at) _rearmS ??= Math.Round(now - at, 2);
            _offSince = null;
            return;
        }
        _offSince ??= now;
        if (now - _offSince <= OffGunS || now < _reArmAt) return;
        _reArmAt = now + OffGunS;
        _rearms++;
        _swapAt ??= now;
        _offGun ??= held;
        var has = me.PlayerPawn.Value?.WeaponServices?.MyWeapons.Any(h => h.Value is { IsValid: true } w && SameGun(w.DesignerName, gun)) == true;
        _d.Trace($"holding {held} in the rep: back on {gun}{(has ? "" : " (given again)")}");
        if (!has) me.GiveNamedItem(gun);
        AddTimer(0.1f, () => { if (me.IsValid) me.ExecuteClientCommandFromServer($"use {gun}"); });
        _d.Flash(KeepUp(gun), 2f);
    }

    /// <summary>Self-test: the bot playing me loses its gun (it is taken, as his G would drop it).</summary>
    void TestTake(CCSPlayerController me, string gun)
    {
        _testTaken = true;
        if (me.PlayerPawn.Value is not { WeaponServices: { } ws } pawn) return;
        foreach (var w in ws.MyWeapons.Select(h => h.Value).Where(w => w is { IsValid: true } && SameGun(w.DesignerName, gun)).ToList())
        {
            pawn.RemovePlayerItem(w!);
            w!.Remove();
        }
        _d.Trace($"test: {gun} taken {TestSwapS} s into the rep");
    }

    /// <summary>The row's gun fields (EndRep).</summary>
    Dictionary<string, object?> GunRow()
    {
        _testSwapped |= _testTaken && Swapped;
        var row = new Dictionary<string, object?> { ["swapped"] = Swapped, ["rearms"] = _rearms, ["off_gun"] = _offGun, ["rearm_s"] = _rearmS };
        NadeRow(row);  // PeekReplay.Nades.cs
        if (_d.Test) row["test_swap"] = _testTaken;
        return row;
    }
}
