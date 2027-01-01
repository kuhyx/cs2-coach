// The follow-up shot after a hit that doesn't kill, idea 1797609176-5 (review 1797609176: 13 of 21 losses had a
// hit on the killer, 32 HP left on average; rows 12-13 a P250 head hit left him on 6 HP and he died 0.07-0.15 s
// later with no second hit). Ported from the peeks drill's pistol follow-up (PeekReplay.Follow.cs, idea
// 1797601184-1), for every hit and gun here. His first hit on the killer that leaves him alive (OnHurt) keeps the
// killer's HP after it ("killer_hp_after") and its time; "followup_s" is the time from it to his next shot
// (OnFire; null: none). A rep he dies in with no shot within FollowS of that hit ends "lost_hit", not "lost": a
// loss (Progress.Record), flashed "6 HP left: fire again at once" (the killer's HP as he died) in place of "LOST"
// and of the first shot's stop line (TradeDrill.Stop.cs): one result line, the HUD budget; the row keeps the stop.
// A bolt-action gun (Bolt) can't fire again for over a second, so it logs followup_s but its loss stays "lost".
// Self-test: once a rep ended traded_moving (TradeDrill.Stop.cs: the bot playing him held still from then on),
// each rep is the staged follow-up rep until one ends lost_hit: the killer has TestHeldHp (the first hit never
// kills), and at that hit the bot playing him drops to 1 HP and can't fire for TestHoldS; its row says
// "test_follow" (coach.tradefollow).
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;

namespace TradeDrill;

public sealed partial class TradeDrill
{
    const float FollowS = 0.25f;   // a hit not followed up by then is lost_hit, if he dies
    const float TestHoldS = 1f;    // self-test: the bot playing him can't fire this long after the hit
    const string LostHit = "lost_hit";
    static readonly string[] Bolt = { "weapon_awp", "weapon_ssg08" };

    float? _hitAt, _followAt;  // his first hit that left the killer alive, his next shot after it (game time)
    int? _killerHpAfter;       // the killer's HP after that hit
    bool _testFollow, _testFollowed;  // self-test: this rep is the follow-up rep; a rep ended lost_hit

    /// <summary>A new rep (ResetLate, after the killer's equip): no hit yet.</summary>
    void ResetFollow()
    {
        (_hitAt, _followAt, _killerHpAfter) = (null, null, null);
        _testFollow = _d.Test && _testMoved && !_testFollowed;
        if (!_testFollow || Killer()?.PlayerPawn.Value is not { } pawn) return;
        pawn.Health = TestHeldHp;  // self-test: the first hit never kills
        Utilities.SetStateChanged(pawn, "CBaseEntity", "m_iHealth");
    }

    /// <summary>His hit on the killer (OnHurt): the first one that leaves him alive is kept.</summary>
    void NoteHit(int health, int group)
    {
        HitSaw();  // TradeDrill.Seen.cs: a hit is a sight
        LogHit(health, group);  // TradeDrill.Shots.cs
        if (health <= 0 || _hitAt != null) return;
        (_hitAt, _killerHpAfter) = (Server.CurrentTime, health);
        if (_testFollow) TestNoFollow();
    }

    /// <summary>His shot (OnFire): the first one after the kept hit.</summary>
    void NoteFollow()
    {
        if (_hitAt is { } h && _followAt == null && Server.CurrentTime > h) _followAt = Server.CurrentTime;
    }

    /// <summary>Self-test: the bot playing him can't follow up and dies to the killer's next hit.</summary>
    void TestNoFollow()
    {
        if (_d.Me()?.PlayerPawn.Value is not { } pawn) return;
        pawn.Health = 1;
        Utilities.SetStateChanged(pawn, "CBaseEntity", "m_iHealth");
        HoldGun(pawn, TestHoldS);
        _d.Trace($"self-test: hit, the killer on {_killerHpAfter} HP; the bot playing him can't fire for {TestHoldS} s");
    }

    /// <summary>Self-test: the gun in his hands can't fire for `s` seconds.</summary>
    static void HoldGun(CCSPlayerPawn pawn, float s)
    {
        if (pawn.WeaponServices?.ActiveWeapon.Value is not { IsValid: true } w) return;
        w.NextPrimaryAttackTick = Server.TickCount + (int)(s / Server.TickInterval);
        Utilities.SetStateChanged(w, "CBasePlayerWeapon", "m_nNextPrimaryAttackTick");
    }

    /// <summary>From the kept hit to his next shot, in seconds (null: no such hit, or no shot after it).</summary>
    public static double? FollowupS(float? hitAt, float? followAt) =>
        hitAt is { } h && followAt is { } f ? Math.Round(f - h, 2) : null;

    /// <summary>A hit left the killer alive and no shot of his came within FollowS after it (not a bolt-action gun).</summary>
    public static bool Unfollowed(string weapon, float? hitAt, double? followup) =>
        hitAt != null && !Bolt.Contains(weapon) && !(followup <= FollowS);

    /// <summary>He died (OnDeath): "lost", or "lost_hit" when his hit that left the killer alive had no follow-up.</summary>
    string Lost()
    {
        if (Current is not { } s || !Unfollowed(s.Me.Weapon, _hitAt, FollowupS(_hitAt, _followAt))) return "lost";
        _d.Trace($"no follow-up: hit, the killer on {_killerHpAfter} HP, no shot within {FollowS} s");
        _testFollowed |= _d.Test;
        return LostHit;
    }

    /// <summary>The row's follow-up fields (LateFields).</summary>
    Dictionary<string, object?> FollowFields()
    {
        var row = new Dictionary<string, object?>
        {
            ["killer_hp_after"] = _killerHpAfter, ["followup_s"] = FollowupS(_hitAt, _followAt),
        };
        if (_d.Test) row["test_follow"] = _testFollow;
        return row;
    }

    /// <summary>The flash's result line for a lost_hit: the killer's HP as he died.</summary>
    string FollowText() =>
        $"{(Killer() is { PawnIsAlive: true } k ? k.PlayerPawn.Value?.Health : null) ?? _killerHpAfter} HP left: fire again at once";
}
