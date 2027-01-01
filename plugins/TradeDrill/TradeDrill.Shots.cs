// Every shot and hit of a rep, and the slow follow-up's word, idea 1798832249-1 (review 1798832249: at Short Stairs
// his follow-ups went from 0.18 s to 0.30-0.47 s and he was never told; the row kept the first hit and the next shot
// only, so the reps that timed out on 35 HP could not say whether he stopped firing, missed or ran out). Each rep row
// logs "shots" (each shot of his, s after the cue), "hits" ([s after the cue, the killer's HP left, hitgroup] each),
// "kill_after_hit_s" (his first hit that left the killer alive to the kill; null: no such hit or no kill) and
// "bullets_left" (in his gun at the end; null: no gun seen). A "traded" or "missed_late" rep whose followup_s
// (Follow.cs) is over FollowS, not with a bolt-action gun, flashes "Again 0.46" in place of the result (Tap.cs
// TapText) and stays what it was; the console has the detail, and no "Spot cleared" goes over it. "again_s" is the
// number shown (null: the usual line).
// Self-test: once a rep ended traded_held (Tap.cs), each rep is the slow follow-up rep until one shows "Again": the
// killer has TestHeldHp, and at the first hit he drops to 1 HP while the bot playing him can't fire for TestAgainS;
// its row says "test_again" (coach.tradeshots).
using System.Globalization;
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;

namespace TradeDrill;

public sealed partial class TradeDrill
{
    const float TestAgainS = 0.4f;  // self-test: the bot playing him can't fire this long after its first hit

    readonly List<float> _shots = new();
    readonly List<object[]> _hits = new();
    float? _killAt;                 // his hit that killed the killer (game time)
    int? _clip;                     // the bullets in his gun, as last seen live or left by his last shot
    float? _firedAt;                // his last shot (game time)
    int _hitGroup;                  // the kept hit's (Follow.cs)
    bool _testAgain, _testAgained;  // self-test: this rep is the slow follow-up rep; one showed "Again"

    /// <summary>A new rep (ResetLate, after the killer's equip): nothing fired yet.</summary>
    void ResetShots()
    {
        _shots.Clear();
        _hits.Clear();
        (_killAt, _firedAt, _clip, _hitGroup) = (null, null, null, 0);
        _testAgain = _d.Test && _testHeld && !_testAgained && !_scaffold;
        if (_testAgain) SetHp(Killer(), TestHeldHp);  // self-test: the first hit never kills
    }

    static void SetHp(CCSPlayerController? p, int hp)
    {
        if (p?.PlayerPawn.Value is not { } pawn) return;
        pawn.Health = hp;
        Utilities.SetStateChanged(pawn, "CBaseEntity", "m_iHealth");
    }

    /// <summary>His hit on the killer (NoteHit, before it keeps the first one that leaves him alive).</summary>
    void LogHit(int health, int group)
    {
        _hits.Add(new object[] { SinceCue(), health, group });
        if (health <= 0) _killAt ??= Server.CurrentTime;
        if (health <= 0 || _hitAt != null) return;
        _hitGroup = group;
        if (!_testAgain) return;
        SetHp(Killer(), 1);  // self-test: the next hit kills, TestAgainS from now
        if (_d.Me()?.PlayerPawn.Value is { } me) HoldGun(me, TestAgainS);
    }

    static int? GunClip(CCSPlayerController? me) =>
        me is { PawnIsAlive: true } && me.PlayerPawn.Value?.WeaponServices?.ActiveWeapon.Value is { IsValid: true } w
        && !IsKnife(w.DesignerName) ? w.Clip1 : null;

    /// <summary>Live, each tick (Watch): the last reading outlasts his death.</summary>
    void SampleClip() => _clip = GunClip(_d.Me()) ?? _clip;

    /// <summary>His shot (OnFire). In its tick Clip1 still counts the bullet (e2e: every kill read one more than the
    /// clip less its shots), and he may die before the next sample, so what it leaves is kept here.</summary>
    void NoteClip(CCSPlayerController? me)
    {
        if (GunClip(me) is not ({ } c and > 0)) return;
        (_clip, _firedAt) = (c - 1, Server.CurrentTime);
    }

    /// <summary>The bullets in his gun at the rep's end; in a shot's tick, what that shot left (NoteClip).</summary>
    int? BulletsLeft() => _firedAt == Server.CurrentTime ? _clip : GunClip(_d.Me()) ?? _clip;

    /// <summary>The follow-up time a rep's result shows: a trade or a too-late kill whose next shot came after FollowS,
    /// not with a bolt-action gun; else null.</summary>
    public static double? SlowFollow(string result, string weapon, double? followup) =>
        result is "traded" or "missed_late" && !Bolt.Contains(weapon) && followup > FollowS ? followup : null;

    double? AgainS(string result) => Current is { } s ? SlowFollow(result, Gun(s), FollowupS(_hitAt, _followAt)) : null;

    /// <summary>The flash's lines for a slow follow-up: "Again 0.46" on the HUD, the rest on the console.</summary>
    string? AgainText(string result) => AgainS(result) is not { } f ? null : string.Create(CultureInfo.InvariantCulture,
        $"Again {f:0.00}\n{HitPlace(_hitGroup)} hit, {_killerHpAfter} HP left, next shot {f:0.00} s later, aim for {FollowS}")
        + (_slow ? "\n" + TradedText() : "");  // Master.cs: its window

    static string HitPlace(int group) => group switch
    {
        HeadGroup => "head", 2 => "chest", 3 => "stomach", 4 or 5 => "arm", 6 or 7 => "leg", 8 => "neck", _ => "body",
    };

    /// <summary>The row's shot fields (LateFields, once a rep).</summary>
    Dictionary<string, object?> ShotRow(string result)
    {
        var again = AgainS(result);
        _testAgained |= _testAgain && again != null;
        var row = new Dictionary<string, object?>
        {
            ["shots"] = _shots.ToArray(), ["hits"] = _hits.ToArray(), ["kill_after_hit_s"] = FollowupS(_hitAt, _killAt),
            ["bullets_left"] = BulletsLeft(), ["again_s"] = again,
        };
        if (_d.Test) row["test_again"] = _testAgain;
        return row;
    }
}
