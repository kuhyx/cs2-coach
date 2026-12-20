// PeekReplay: a pistol head hit is followed up, idea 1797601184-1 (review 1797601184: the bot is Game.Sturdy,
// 100 HP, armor and a helmet, so a P250 head tap (about 97) or a USP one (about 70) never kills; six head-first
// losses that day had exactly 1 hit, and at one he fired just once). His first hit (OnHurt), if on the head and
// the bot lives, keeps the bot's HP after it ("bot_hp_after") and the hit's time; "followup_s" is the time from
// it to his next weapon_fire (null: none). On a pistol spot (the spot's gun, PeekReplay.Pistol.cs Pistols) a
// rep he dies in with no shot within FollowS of that hit ends "no_followup", a loss (Progress.Record), and
// the flash's headline (the result line) is "HEAD HIT, 30 HP LEFT: TAP AGAIN" (DuelText's own head line left
// out). It doesn't contradict pistol_spam: that one is before any hit, and its 0.30 s reset fits in 0.45 s.
// Self-test: once the swap rep is done (PeekReplay.Gun.cs), the next rep staged for nothing else is the
// follow-up rep: any gun counts as a pistol, the bot has TestSprayHp (its first hit, told head, never kills),
// and at that hit the bot playing me drops to 1 HP and can't fire for TestHoldS (no `use` or keys for a
// bot), until a rep ended no_followup; its row says "test_follow" (coach.peekfollow).
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    const float FollowS = 0.45f;   // a head hit not followed up by then is no_followup, if he dies
    const float TestHoldS = 1f;    // self-test: the bot playing me can't fire this long after the head hit
    const string NoFollowup = "no_followup";

    float? _headAt;      // his first hit was on the head and the bot lived: its time (game time)
    int? _botHpAfter;    // the bot's HP after it
    bool _testFollow;    // self-test: this rep is the follow-up rep
    bool _testFollowed;  // self-test: a rep ended no_followup

    /// <summary>A new rep (ResetGun, after the other staged reps are picked): no head hit yet.</summary>
    void ResetFollow(CCSPlayerController bot)
    {
        _headAt = null;
        _botHpAfter = null;
        _testFollow = _d.Test && !TestAfk && !_testPush && !_testSpray && !_testSwap && _testSwapped && !(_testFollowed && HeldStaged);
        ResetLate();  // PeekReplay.LateFollow.cs: the first follow-up rep is a slow win
        ResetHeld();  // PeekReplay.Held.cs: then two held ones
        if (!_testFollow || bot.PlayerPawn.Value is not { } pawn) return;
        pawn.Health = TestSprayHp;  // self-test: the head hit never kills
        Utilities.SetStateChanged(pawn, "CBaseEntity", "m_iHealth");
    }

    /// <summary>His first hit on the bot (OnHurt, _firstHead set), the bot's HP after it: true if it killed (one shot).</summary>
    bool FirstHit(int health)
    {
        if (_firstHead != true || health <= 0) return health <= 0;
        _headAt = Server.CurrentTime;
        _botHpAfter = health;
        if (_testFollow) TestNoFollow();
        return false;
    }

    /// <summary>Self-test: the bot playing me can't follow up (the staged slow win: not for long, PeekReplay.LateFollow.cs)
    /// and dies to the next hit.</summary>
    void TestNoFollow()
    {
        if (TestHeldHit(_d.Bot(), _d.Me())) return;  // PeekReplay.Held.cs
        var slow = TestLateHit(_d.Bot(), _d.Me());
        if (_d.Me()?.PlayerPawn.Value is not { } pawn) return;
        if (!slow) Set(_d.Me(), 1);
        var hold = slow ? TestLateS : TestHoldS;
        if (pawn.WeaponServices?.ActiveWeapon.Value is { IsValid: true } w)
        {
            w.NextPrimaryAttackTick = Server.TickCount + (int)(hold / Server.TickInterval);
            Utilities.SetStateChanged(w, "CBasePlayerWeapon", "m_nNextPrimaryAttackTick");
        }
        _d.Trace($"self-test: head hit, {_botHpAfter} HP left; the bot playing me can't fire for {hold} s");
    }

    /// <summary>From the head hit to his next shot, in seconds (null: no head hit that left the bot alive, or no shot after).</summary>
    public static double? FollowupS(float? headAt, IReadOnlyList<float> shots) =>
        headAt is { } h && shots.Where(t => t > h).Select(t => (float?)t).FirstOrDefault() is { } n ? Math.Round(n - h, 2) : null;

    /// <summary>A pistol head hit left the bot alive and no shot of his came within FollowS after it.</summary>
    public static bool Unfollowed(bool pistol, float? headAt, double? followup) => pistol && headAt != null && !(followup <= FollowS);

    /// <summary>He died (OnDeath): "lost", or "no_followup" on a pistol spot whose head hit he didn't follow up.</summary>
    string Lost()
    {
        if (Unthrown) return NadeUnused;  // PeekReplay.Nades.cs
        if (HeldLost() is { } held) return held;  // PeekReplay.Held.cs
        if (!Unfollowed(FollowPistol, _headAt, FollowupS(_headAt, _shotAt))) return "lost";
        _d.Trace($"no follow-up: head hit, {_botHpAfter} HP left, no shot within {FollowS} s");
        _testFollowed |= _d.Test;
        return NoFollowup;
    }

    /// <summary>The row's follow-up fields (in PistolRow).</summary>
    void FollowRow(Dictionary<string, object?> row)
    {
        row["bot_hp_after"] = _botHpAfter;
        row["followup_s"] = FollowupS(_headAt, _shotAt);
        LateRow(row);  // PeekReplay.LateFollow.cs
        HeldRow(row);  // PeekReplay.Held.cs
        if (_d.Test) row["test_follow"] = _testFollow;
    }

    /// <summary>The flash's headline for a no_followup (Told).</summary>
    string FollowText() => $"HEAD HIT, {_botHpAfter} HP LEFT: TAP AGAIN";
}
