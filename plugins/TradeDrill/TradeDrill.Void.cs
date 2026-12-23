// A rep the killer died in by another hand is void (review 1797609737: a missed_noshot and a missed_unseen
// rep ended with killer_hp_end 0 and dmg_dealt 0, the killer dead at the end of the window without his hit,
// and both counted against his trade %). OnDeath notes the killer's death in Wait and Live: who ("world",
// "self", "mate", a player's name, "me"), the weapon, seconds since the cue (negative before it). One not by
// him ends the rep "void" at once; a miss whose killer is dead at the window's end, his death unseen, is void
// too ("by": "unknown"). A void rep logs "killer_died_by", stays out of Progress.Record (no try, no stage,
// no hint, no clear) and serves the same spot and try again; coach.tradevoid leaves it out of the score.
// killer_hp_end comes only from a live pawn, null otherwise (TradeDrill.Late.cs).
// Self-test: the 4th counted rep's killer takes his own life just after its cue, once (coach.tradevoid).
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Timers;
using DrillCore;

namespace TradeDrill;

public sealed partial class TradeDrill
{
    const string Void = "void";
    const int TestVoidTries = 3;     // self-test: the rep after this many counted ones is voided
    const float TestVoidS = 0.1f;    // ... this long after its cue, before anyone fights

    Dictionary<string, object?>? _killerDied;
    bool _testVoided;

    void ResetVoid() => _killerDied = null;

    /// <summary>The killer died in Wait or Live: noted; by another hand than his, the rep ends void (true).</summary>
    bool KillerDied(EventPlayerDeath e)
    {
        if (_phase is not (Phase.Wait or Phase.Live) || !IsKiller(e.Userid)) return false;
        var a = e.Attacker;
        var by = a == null || !a.IsValid ? "world" : _d.IsMe(a) ? "me" : IsKiller(a) ? "self" : IsMate(a) ? "mate" : a.PlayerName;
        _killerDied = new() { ["by"] = by, ["weapon"] = e.Weapon, ["s"] = MathF.Round(Server.CurrentTime - (_cueT ?? _cueAt), 2) };
        _d.Trace($"killer died: by {by} with {e.Weapon}");
        if (by == "me") return false;  // his kill: traded (Live) or, before the cue, the rep again
        EndRep(Void);
        return true;
    }

    /// <summary>A miss whose killer lies dead at its end, his death not seen: void.</summary>
    string Voided(string result)
    {
        if (!result.StartsWith("missed") || Killer() is not { } k || Alive(k)) return result;
        _killerDied ??= new() { ["by"] = "unknown", ["weapon"] = null, ["s"] = null };
        return Void;
    }

    /// <summary>His pawn alive and above 0 HP (on his death event the pawn may not say dead yet).</summary>
    static bool Alive(CCSPlayerController k) => k.PawnIsAlive && k.PlayerPawn.Value is { Health: > 0 };

    /// <summary>The row's void fields, and "parked" (Model.Park.cs): a void rep is no rep of its spot, never its first back.</summary>
    Dictionary<string, object?> VoidRow(string result) => new()
    {
        ["killer_died_by"] = _killerDied?["by"] is "me" ? null : _killerDied,
        ["parked"] = result != Void && _progress!.Returned,
    };

    string VoidText() => $"VOID: not your kill, again\nthe killer died ({_killerDied?["by"]}): not counted";

    /// <summary>Self-test, at the cue: the rep after TestVoidTries counted ones, once, the killer takes his own life.</summary>
    void TestVoid(CCSPlayerController killer)
    {
        if (!_d.Test || _testVoided || _progress?.Tries.Sum() != TestVoidTries || Drill<Session>.IsSkipMe(Current?.Label ?? "")) return;  // its spot comes again: not the skipped one
        _testVoided = true;
        AddTimer(TestVoidS, () =>
        {
            if (_phase != Phase.Live || !killer.IsValid || !killer.PawnIsAlive) return;
            _d.Trace("self-test: the killer dies by his own hand, a void rep");
            killer.CommitSuicide(false, true);
        }, TimerFlags.STOP_ON_MAPCHANGE);
    }
}
