// When he found the killer, and kills that came too late (review 1797606066: 3 of his 4 kills
// came 0.45-1.38 s after the rep ended "missed" and were lost, the rows could not tell "never
// found him" from "found him late"). Each rep row gets saw_s (the first tick he sees the killer: a head
// trace or his first hit, TradeDrill.Seen.cs), first_shot_s (his first shot), both seconds after the cue,
// dmg_dealt and killer_hp_end (null when his pawn is dead); a miss says why: missed_unseen (never saw him), missed_noshot
// (saw him, no shot) or missed_late (shot, no kill in time). A kill of the killer within LateS
// of a miss is logged {event: "late_kill", spot, late_s} and flashed "LATE 5.6" (cue to kill, Words.cs).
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
        LoadFlinch();  // TradeDrill.Flinch.cs
    }

    void ResetLate()
    {
        _sawS = _shotS = _lateShotS = null;
        _dmgDealt = 0;
        ResetArmor();  // TradeDrill.Armor.cs
        ResetVoid();  // TradeDrill.Void.cs
        ResetFollow();  // TradeDrill.Follow.cs
        ResetFlinch();  // TradeDrill.Flinch.cs
        ResetSight();  // TradeDrill.Sight.cs
        ResetSeen();  // TradeDrill.Seen.cs
        ResetHold();  // TradeDrill.Hold.cs
        ResetTap();  // TradeDrill.Tap.cs
        ResetShots();  // TradeDrill.Shots.cs
    }

    float SinceCue() => _cueT is { } t ? MathF.Round(Server.CurrentTime - t, 2) : 0f;

    /// <summary>Live, each tick: the first one he sees the killer (TradeDrill.Seen.cs), and his armor, once.</summary>
    void Watch()
    {
        if (Killer() is { } killer) NoteArmor(killer);  // TradeDrill.Armor.cs
        WatchSeen();  // TradeDrill.Seen.cs
        SampleClip();  // TradeDrill.Shots.cs
        Watched();  // TradeDrill.Sight.cs
    }

    HookResult OnFire(EventWeaponFire e, GameEventInfo info)
    {
        if (_phase == Phase.Live) NoteKillerShot(e.Userid);  // TradeDrill.Sight.cs
        if (_phase != Phase.Live && _missedAt != null && _d.IsMe(e.Userid) && !e.Weapon.Contains("knife")) _lateShotS ??= SinceCue();
        if (!Bursting || !_d.IsMe(e.Userid) || e.Weapon.Contains("knife")) return HookResult.Continue;
        BurstShot(e.Userid);  // TradeDrill.Shots.cs
        if (_phase != Phase.Live) return HookResult.Continue;  // after a miss: the late_kill row's only
        _shotS ??= SinceCue();
        _shots.Add(SinceCue());  // TradeDrill.Shots.cs
        NoteClip(e.Userid);  // TradeDrill.Shots.cs
        NoteShotPos(e.Userid);  // TradeDrill.Seen.cs
        FirstShot(e.Userid, Current);  // TradeDrill.Stop.cs
        NoteFollow();  // TradeDrill.Follow.cs
        NoteTap();  // TradeDrill.Tap.cs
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
            ["saw_s"] = _sawS, ["first_shot_s"] = _shotS, ["dmg_dealt"] = _dmgDealt, ["said"] = Said(result),
            ["killer_hp_end"] = k != null && Alive(k) ? k.PlayerPawn.Value?.Health : null,  // a dead pawn's is no reading (Void.cs)
        }.Concat(ArmorFields()).Concat(FollowFields()).Concat(FlinchFields()).Concat(SwingFields()).Concat(SightFields()).Concat(SeenFields()).Concat(HoldRow())
            .Concat(TapRow()).Concat(ShotRow(result)).ToDictionary(kv => kv.Key, kv => kv.Value);
    }

    /// <summary>He killed the killer after the rep ended missed: logged, flashed, not a trade.</summary>
    bool LateKill(EventPlayerDeath e)
    {
        if (_phase is not (Phase.Pause or Phase.Done) || _missedAt is not { } at || !IsKiller(e.Userid) || !_d.IsMe(e.Attacker))
            return false;
        var late = MathF.Round(Server.CurrentTime - at, 2);
        _missedAt = null;
        if (late > LateS) return false;
        _d.Row(new Dictionary<string, object?> { ["event"] = "late_kill", ["lap"] = _progress?.Lap, ["spot"] = _missedSpot, ["late_s"] = late, ["burst"] = LateBurst(), ["said"] = _d.Flash(Word("LATE", SinceCue()), 2f) });
        _d.Console(Split(SinceCue()));
        _d.Trace($"late kill: {late} s");
        return true;
    }
}
