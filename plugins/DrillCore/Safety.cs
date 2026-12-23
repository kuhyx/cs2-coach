// No shooting between reps (idea 1797519772-8; review 1797519772: 143 of his 239 shots in the
// crosshair drill were idle, fired in the pause instead of reading the board). A drill calls
// Hold() on every tick while no rep runs: each gun he holds is empty (clip and reserve 0, so a
// click only clicks dry) and every weapon's next attack, the knife's too, is pushed past the tick
// (again after a weapon switch, whose draw resets it). Each new attack press is an idle click
// (one held on from the rep is not), counted for the HUD ("idle 3") and the next rep's row. The
// rep's own Game.Equip gives a fresh, loaded gun. Shared, so every drill with a pause can use it
// (peeks: idea 1797596495-4).
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;

namespace DrillCore;

public sealed class Safety
{
    const int AheadTicks = 64;  // an attack pushed this far past the tick, renewed half way

    bool _down;     // attack held at the last Hold()
    int _last = -9; // the last Hold()'s tick: after a gap (a rep), a held attack is no new press

    /// <summary>Idle clicks (attack presses while no rep runs) this session.</summary>
    public int Total { get; private set; }

    /// <summary>Idle clicks since the last Take().</summary>
    public int Since { get; private set; }

    /// <summary>Shots that still went off while no rep ran (the drill's weapon_fire), since Take().</summary>
    public int Fired { get; set; }

    /// <summary>A tick with no rep running: his weapons locked, a new attack press counted.
    /// `press`: a self-test's bot "holds" attack (a bot's buttons can't be set).</summary>
    public void Hold(CCSPlayerController? me, bool press = false)
    {
        if (me is not { PawnIsAlive: true } || me.PlayerPawn.Value is not { WeaponServices: { } ws } pawn)
        {
            _down = false;
            return;
        }
        var keys = pawn.MovementServices is { } m ? (PlayerButtons)m.Buttons.ButtonStates[0] : 0;
        var down = press || (keys & PlayerButtons.Attack) != 0;
        var tick = Server.TickCount;
        if (down && !_down && tick - _last <= 1) { Total++; Since++; }
        _down = down;
        _last = tick;
        foreach (var h in ws.MyWeapons)
        {
            if (h.Value is not { IsValid: true } w) continue;
            if (w.Clip1 > 0) { w.Clip1 = 0; Utilities.SetStateChanged(w, "CBasePlayerWeapon", "m_iClip1"); }
            if (w.ReserveAmmo[0] > 0) { w.ReserveAmmo[0] = 0; Utilities.SetStateChanged(w, "CBasePlayerWeapon", "m_pReserveAmmo"); }
            if (w.NextPrimaryAttackTick < tick + AheadTicks / 2)
            {
                w.NextPrimaryAttackTick = tick + AheadTicks;
                Utilities.SetStateChanged(w, "CBasePlayerWeapon", "m_nNextPrimaryAttackTick");
            }
            if (w.NextSecondaryAttackTick < tick + AheadTicks / 2)
            {
                w.NextSecondaryAttackTick = tick + AheadTicks;
                Utilities.SetStateChanged(w, "CBasePlayerWeapon", "m_nNextSecondaryAttackTick");
            }
        }
    }

    /// <summary>Could he fire now: alive, and a weapon he holds has a round in it or a knife's
    /// swing, its next attack due. Read just before a rep's fresh gun: false after a held pause.</summary>
    public static bool Armed(CCSPlayerController? me)
    {
        if (me is not { PawnIsAlive: true } || me.PlayerPawn.Value?.WeaponServices is not { } ws) return false;
        var tick = Server.TickCount;
        return ws.MyWeapons.Any(h => h.Value is { IsValid: true } w && w.NextPrimaryAttackTick <= tick
                                     && (w.Clip1 > 0 || w.ReserveAmmo[0] > 0 || w.DesignerName.Contains("knife") || w.DesignerName.Contains("bayonet")));
    }

    /// <summary>The idle clicks and fired shots since the last Take(), and his gun's state now
    /// ("armed"), for a rep's row; starts the next count.</summary>
    public Dictionary<string, object?> Take(CCSPlayerController? me)
    {
        var row = new Dictionary<string, object?> { ["idle"] = Since, ["idle_fired"] = Fired, ["idle_armed"] = Armed(me) };
        (_took, Since, Fired) = ((Since, Fired), 0, 0);
        return row;
    }

    (int Since, int Fired) _took;  // what the last Take() counted

    /// <summary>The rep of the last Take() ends without a row (!skip): its pause's clicks and shots go to the next rep's.</summary>
    public void GiveBack()
    {
        Since += _took.Since;
        Fired += _took.Fired;
        _took = default;
    }
}
