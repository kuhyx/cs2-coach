// StrafeFlow: the AK only (review 1797522918: he had the knife out from about t=60 s, cue speeds of
// 224-250 u/s show it, so about two thirds of that session was off the rifle and its speeds).
// The knife is gone since StrafeFlow.NoShot.cs; this is the guard behind it. Each tick his held
// weapon is read: not the session's gun (any other, or none: he dropped it), he is put back on it
// (`use`, or the whole equip again when he no longer has it; each try at most every ReArmS) and no
// cue comes until he is. A cue running then (A/D or STOP) is not judged: one
// {"result": "wrong_weapon", "weapon", "phase", "dir", "off", "after", "level", "name", "clean": false}
// row, "AK ONLY" on the HUD, and a new cue after OffRestS. Like a missed cue it is no stop: not in his
// stops, clean %, streak or level window. Every stop and no_move row says the "weapon" he held.
// Self-test: on its 4th stop's cue the bot drops its gun (it is taken: a bot takes no `use`).
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace StrafeFlow;

public sealed partial class StrafeFlow
{
    const float ReArmS = 0.5f;    // put him back on the gun at most this often
    const float OffRestS = 1f;    // a cue cut off the gun: the next one this long after
    const int TestOffAfter = 3;   // self-test: off the gun on the cue after this many stops
    float _reArmAt = -1f;
    bool _testOff;                // self-test: the knife was taken out

    /// <summary>The weapon in his hands now ("none": nothing).</summary>
    static string Held(CCSPlayerController? me) =>
        me?.PlayerPawn.Value?.WeaponServices?.ActiveWeapon.Value is { IsValid: true } w ? w.DesignerName : "none";

    /// <summary>His session gun in hand (true), else he is put back on it, a cue running then cut.</summary>
    bool OnGun(CCSPlayerController me, Session s, float now)
    {
        if (_d.Test && !_testOff && _phase == Phase.Move && _n.Stops == TestOffAfter) TestOff(me, s);
        var held = Held(me);
        if (held == s.Weapon) return true;
        ReArm(me, s, now, held);
        if (_phase == Phase.Rest) { _nextAt = MathF.Max(_nextAt, now + ReArmS); return false; }
        if (_phase is not (Phase.Move or Phase.Stop)) return false;
        _n.Off++;
        _d.Row(new Dictionary<string, object?>
        {
            ["result"] = "wrong_weapon", ["weapon"] = held, ["phase"] = _phase.ToString().ToLowerInvariant(),
            ["dir"] = Name(_dir), ["off"] = _n.Off, ["after"] = _n.Stops, ["level"] = _n.Level, ["name"] = L.Name,
            ["clean"] = false,
        });
        _d.Trace($"off the gun ({held}) in {_phase} after stop {_n.Stops}: not judged");
        Say("AK ONLY: back on the AK, this one doesn't count", 2f, now);
        Rest(now + OffRestS);
        return false;
    }

    /// <summary>Back on the gun: `use` it, or equip him again when he has none; the knife stripped.</summary>
    void ReArm(CCSPlayerController me, Session s, float now, string held)
    {
        if (now < _reArmAt) return;
        _reArmAt = now + ReArmS;
        var has = me.PlayerPawn.Value?.WeaponServices?.MyWeapons.Any(h => h.Value is { IsValid: true } w && w.DesignerName == s.Weapon) == true;
        _d.Trace($"holding {held}: back on {s.Weapon}{(has ? "" : " (equipped again)")}");
        if (!has) Game.Equip(me, Game.Fragile(new Side { Weapon = s.Weapon }));
        AddTimer(0.1f, () =>
        {
            if (!me.IsValid) return;
            me.ExecuteClientCommandFromServer($"use {s.Weapon}");
            Dry(me);
        });
    }

    /// <summary>Self-test: the bot playing him drops its gun on a cue (once): a bot takes no `use`,
    /// so the gun is taken from it, as his G would; he holds nothing, the whole equip comes again.</summary>
    void TestOff(CCSPlayerController me, Session s)
    {
        _testOff = true;
        if (me.PlayerPawn.Value is not { WeaponServices: { } ws } pawn) return;
        foreach (var w in ws.MyWeapons.Select(h => h.Value).Where(w => w is { IsValid: true } && w.DesignerName == s.Weapon).ToList())
        {
            pawn.RemovePlayerItem(w!);
            w!.Remove();
        }
        _d.Trace($"test: {s.Weapon} dropped on the cue after stop {_n.Stops}");
    }
}
