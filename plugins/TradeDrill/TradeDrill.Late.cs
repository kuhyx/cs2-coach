// When he found the killer, and kills that came too late (review 1797606066: 3 of his 4 kills
// came 0.45-1.38 s after the rep ended "missed" and were lost, the rows could not tell "never
// found him" from "found him late"). Each rep row gets saw_s (the first tick the killer is
// spotted by him, Game.Spotted), first_shot_s (his first shot), both seconds after the cue,
// dmg_dealt and killer_hp_end (null when his pawn is dead); a miss says why: missed_unseen (never saw him), missed_noshot
// (saw him, no shot) or missed_late (shot, no kill in time). A kill of the killer within LateS
// of a miss is logged {event: "late_kill", spot, late_s} and flashed "LATE by 0.4 s: not a trade".
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace TradeDrill;

public sealed partial class TradeDrill
{
    const float LateS = 2f;  // a kill this long after a miss: late_kill

    float? _sawS, _shotS, _missedAt;
    int _dmgDealt, _missedSpot;

    void LoadLate()
    {
        RegisterEventHandler<EventWeaponFire>(OnFire);
        RegisterListener<Listeners.OnTick>(Hold);  // TradeDrill.Hold.cs
    }

    void ResetLate()
    {
        _sawS = _shotS = null;
        _dmgDealt = 0;
        ResetArmor();  // TradeDrill.Armor.cs
        ResetVoid();  // TradeDrill.Void.cs
        ResetFollow();  // TradeDrill.Follow.cs
        ResetSight();  // TradeDrill.Sight.cs
        ResetHold();  // TradeDrill.Hold.cs
    }

    float SinceCue() => _cueT is { } t ? MathF.Round(Server.CurrentTime - t, 2) : 0f;

    /// <summary>Live, each tick: the first one the killer is spotted by him (not on the self-test's staged miss,
    /// TradeDrill.Test.cs), and his armor, once.</summary>
    void Watch()
    {
        if (Killer() is { } killer) NoteArmor(killer);  // TradeDrill.Armor.cs
        if (_sawS == null && !_testMiss && _d.Me() is { } me && Killer() is { } k && Game.Spotted(k, me)) _sawS = SinceCue();
        Watched();  // TradeDrill.Sight.cs
    }

    HookResult OnFire(EventWeaponFire e, GameEventInfo info)
    {
        if (_phase != Phase.Live || !_d.IsMe(e.Userid) || e.Weapon.Contains("knife")) return HookResult.Continue;
        _shotS ??= SinceCue();
        FirstShot(e.Userid, Current);  // TradeDrill.Stop.cs
        NoteFollow();  // TradeDrill.Follow.cs
        return HookResult.Continue;
    }

    /// <summary>Why the trade window ran out.</summary>
    string Missed() => _sawS == null ? "missed_unseen" : _shotS == null ? "missed_noshot" : "missed_late";

    /// <summary>The rep row's timing and damage fields; a miss's time is kept for a late kill.</summary>
    Dictionary<string, object?> LateFields(string result)
    {
        if (result.StartsWith("missed") || result is NoSwing or BlindFire)
        {
            _missedAt = Server.CurrentTime;
            _missedSpot = _progress!.Current + 1;
        }
        var k = Killer();
        return new Dictionary<string, object?>
        {
            ["saw_s"] = _sawS, ["first_shot_s"] = _shotS, ["dmg_dealt"] = _dmgDealt,
            ["killer_hp_end"] = k != null && Alive(k) ? k.PlayerPawn.Value?.Health : null,  // a dead pawn's is no reading (Void.cs)
        }.Concat(ArmorFields()).Concat(FollowFields()).Concat(SwingFields()).Concat(SightFields()).Concat(HoldRow()).ToDictionary(kv => kv.Key, kv => kv.Value);
    }

    /// <summary>He killed the killer after the rep ended missed: logged, flashed, not a trade.</summary>
    bool LateKill(EventPlayerDeath e)
    {
        if (_phase is not (Phase.Pause or Phase.Done) || _missedAt is not { } at || !IsKiller(e.Userid) || !_d.IsMe(e.Attacker))
            return false;
        var late = MathF.Round(Server.CurrentTime - at, 2);
        _missedAt = null;
        if (late > LateS) return false;
        _d.Row(new Dictionary<string, object?> { ["event"] = "late_kill", ["lap"] = _progress?.Lap, ["spot"] = _missedSpot, ["late_s"] = late });
        _d.Flash($"LATE by {late:0.0#} s: not a trade", 2f);
        _d.Trace($"late kill: {late} s");
        return true;
    }
}
