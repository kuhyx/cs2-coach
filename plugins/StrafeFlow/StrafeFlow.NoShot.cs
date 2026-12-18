// StrafeFlow: no shooting, for real (review 1797520644: the rule is no shooting, yet he fired 2 shots
// in one attempt and 3 in the other). After the equip his rifle is empty (clip and reserve 0) and his
// knife is gone, so a click fires nothing, swings nothing and has no weapon to switch to (the rifle's
// speeds are the drill's). Each attack press while the reps run is still a {"event": "shot"} row and
// flashes the rule on the HUD; every stop row says how many presses so far ("shots") and whether he
// had nothing to shoot then ("dry").
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace StrafeFlow;

public sealed partial class StrafeFlow
{
    const string NoShooting = "NO SHOOTING: A/D only";
    bool _attack;  // attack held at the last tick

    static bool Knife(string name) => name.Contains("knife") || name.Contains("bayonet");

    /// <summary>His weapons now: the knife taken, each gun emptied.</summary>
    void Dry(CCSPlayerController me)
    {
        if (me.PlayerPawn.Value is not { WeaponServices: { } ws } pawn) return;
        var held = ws.MyWeapons.Select(h => h.Value).Where(w => w is { IsValid: true }).Select(w => w!).ToList();
        var names = string.Join(", ", held.Select(w => w.DesignerName));  // read before a removal
        foreach (var w in held)
        {
            if (Knife(w.DesignerName)) { pawn.RemovePlayerItem(w); w.Remove(); continue; }
            w.Clip1 = 0;
            Utilities.SetStateChanged(w, "CBasePlayerWeapon", "m_iClip1");
            w.ReserveAmmo[0] = 0;
            Utilities.SetStateChanged(w, "CBasePlayerWeapon", "m_pReserveAmmo");
        }
        // the removed knife leaves his weapons later than the next frame (that trace still read -1)
        AddTimer(0.5f, () => { if (me.IsValid) _d.Trace($"dry: {names}; {Ammo(me)} rounds left"); });
    }

    /// <summary>Rounds he could fire (clip and reserve of every gun), -1 for a knife: 0 means nothing to shoot.</summary>
    static int Ammo(CCSPlayerController me)
    {
        if (me.PlayerPawn.Value?.WeaponServices is not { } ws) return 0;
        var n = 0;
        foreach (var h in ws.MyWeapons)
        {
            if (h.Value is not { IsValid: true } w) continue;
            if (Knife(w.DesignerName)) return -1;
            n += Math.Max(0, w.Clip1) + Math.Max(0, w.ReserveAmmo[0]);
        }
        return n;
    }

    /// <summary>Every tick of the reps: an attack press is a shot row and the rule flashed.
    /// Self-test: the bot playing him "holds" attack through the rest after his second stop.</summary>
    void Shots(CCSPlayerController me)
    {
        var keys = me.Pawn.Value?.MovementServices is { } m ? (PlayerButtons)m.Buttons.ButtonStates[0] : 0;
        if (_d.Test && _phase == Phase.Rest && _n.Stops == 2) keys |= PlayerButtons.Attack;
        var attack = (keys & PlayerButtons.Attack) != 0;
        if (attack && !_attack)
        {
            _n.Shots++;
            var w = me.PlayerPawn.Value?.WeaponServices?.ActiveWeapon.Value;
            _d.Row(new Dictionary<string, object?>
            {
                ["event"] = "shot", ["shot"] = _n.Shots, ["phase"] = _phase.ToString().ToLowerInvariant(),
                ["weapon"] = w?.DesignerName, ["ammo"] = Ammo(me),
            });
            _d.Trace(NoShooting);  // off the HUD: PART 1 already says it (his guns are empty)
            _d.Trace($"shot {_n.Shots} in {_phase}: {Ammo(me)} rounds");
        }
        _attack = attack;
    }
}
