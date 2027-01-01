// No knife in the trade window (review 1797606066: on spot 8 he pulled the knife after the cue in
// both laps, 1.4 s and 1.7 s of it, and both reps timed out with 0 hits). Each tick of Wait and Live
// his held weapon is read: the knife out for more than KnifeS, he is put back on his gun (`use`, again
// every KnifeS while it stays out). After the cue the rep is then "knifed" and "GUN OUT: no knife in a
// trade" flashes: a knifed rep is no trade, a kill in it ends "knifed" (traded false, a non-trade in
// Progress), the row logs "knifed". Before the cue it marks nothing: the cue waits for his gun (Gun.cs).
// DrillCore's Safety locks his weapons between reps only, so it is not used here.
// Self-test: the bot playing him takes no `use`, so its 3rd rep it holds the knife alone, gets its gun
// back TestGunBackS into the wait (the cue waits for the draw) and loses it again at the cue.
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Timers;
using DrillCore;

namespace TradeDrill;

public sealed partial class TradeDrill
{
    const float KnifeS = 0.3f;   // the knife out this long: back on the gun; after the cue the rep is knifed
    const float TestGunBackS = 1.5f;  // self-test: the knife rep's bot gets its gun back this long after its spawn

    float? _knifeAt;             // the knife in his hands since
    bool _knifed;                // after this rep's cue he had the knife out (row "knifed")
    bool _testGunBack;           // self-test: the knife rep's gun is back until its cue

    void ResetKnife() => (_knifeAt, _knifed) = (null, false);

    static bool IsKnife(string name) => name.Contains("knife") || name.Contains("bayonet");

    /// <summary>Wait and Live, each tick: the knife out over KnifeS puts him back on his gun.</summary>
    void NoKnife(Spot s, float now)
    {
        if (_d.Me() is not { } me || me.PlayerPawn.Value?.WeaponServices?.ActiveWeapon.Value is not { IsValid: true } w
            || !IsKnife(w.DesignerName))
        {
            _knifeAt = null;
            return;
        }
        _knifeAt ??= now;
        if (now - _knifeAt <= KnifeS) return;
        _knifeAt = now;
        me.ExecuteClientCommandFromServer($"use {Gun(s)}");
        if (_phase != Phase.Live) return;  // in the wait: no mark, the HUD says "Gun out" (Gun.cs)
        if (!_knifed) _d.Trace($"knife out over {KnifeS} s in {_phase}: back on {Gun(s)}, the rep knifed");
        _knifed = true;
        _d.Flash("GUN OUT: no knife in a trade", 1.5f);
    }

    /// <summary>StartRep, after his equip: the self-test's 3rd rep, the bot playing him holds the knife alone.</summary>
    void TestKnife(CCSPlayerController me)
    {
        if (!_d.Test || _progress is not { } p || p.Tries.Sum() != 2) return;
        me.RemoveWeapons();
        me.GiveNamedItem("weapon_knife");
        _d.Trace("self-test: the bot playing him has the knife alone this rep");
        AddTimer(TestGunBackS, () =>
        {
            if (_phase != Phase.Wait || !me.IsValid || Current is not { } s) return;
            _testGunBack = true;
            Game.Equip(me, Game.Fragile(Armed(s)));
            _d.Trace("self-test: its gun is back, the cue waits for it");
        }, TimerFlags.STOP_ON_MAPCHANGE);
    }

    /// <summary>The cue's tick (Gun.cs): the self-test's knife rep has the knife alone again from here.</summary>
    void TestKnifeAtCue()
    {
        if (!_testGunBack || _d.Me() is not { } me) return;
        _testGunBack = false;
        me.RemoveWeapons();
        me.GiveNamedItem("weapon_knife");
    }
}
