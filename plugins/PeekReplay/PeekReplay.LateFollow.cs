// PeekReplay: a pistol win with a slow follow-up is not counted, idea 1797684756-2 (review 1797684756: the rule
// says tap again within FollowS (PeekReplay.Follow.cs) after a head hit the bot lives, but CZ wins with follow-ups
// of 0.46, 0.48 and 0.52 s still counted). A won rep on a pistol spot whose head hit left the bot alive and whose
// next shot came later than FollowS after it is "won_slow_followup" (a moving or exposed win stays that): not
// counted (Progress.Record's clean false), and a loss for the spot (Loss: the hints and the jitter's losses in a
// row), the same as a no_followup. The result line (HUD budget: no new line) says "WON, follow-up 0.52 s: not
// counted". The row's "followup_s" already has the time.
// Self-test: the follow-up rep (PeekReplay.Follow.cs) is staged twice: first as this win (the bot has 1 HP after
// his head hit, the bot playing me has TestSprayHp and can't fire for TestLateS), then as the no_followup.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    const string WonSlow = "won_slow_followup";
    const float TestLateS = 0.6f;  // self-test: the bot playing me can't fire this long after the head hit (over FollowS)

    bool _testLate;     // self-test: this follow-up rep is the slow win
    bool _testLated;   // self-test: a rep ended won_slow_followup

    /// <summary>A won rep's result (EndRep): won_moving, won_exposed, won_slow_followup, won_slow_trigger, or "won".</summary>
    string WonResult()
    {
        if (Moving) return WonMoving;  // PeekReplay.Stop.cs
        if (Exposed) return WonExposed;  // PeekReplay.Expose.cs
        if (!_d.On("slow_followup") || FollowupS(_headAt, _shotAt) is not { } f || !Unfollowed(FollowPistol, _headAt, f)) return SlowTrigger ? WonTrig : "won";  // PeekReplay.Trigger.cs
        _d.Trace($"won, but the follow-up came {f:0.00} s after the head hit (over {FollowS} s)");
        _testLated |= _d.Test;
        return WonSlow;
    }

    /// <summary>The spot's gun is a pistol (the self-test's follow-up rep: any gun).</summary>
    bool FollowPistol => _testFollow || Current is { } s && IsPistol(s.Me.Weapon.Replace("weapon_", ""));

    /// <summary>The flash's headline for a won_slow_followup (Told).</summary>
    string LateText() => $"WON, follow-up {FollowupS(_headAt, _shotAt):0.00} s: not counted";

    /// <summary>Self-test: the follow-up rep is this one (ResetFollow): the slow win, until one ended won_slow_followup.</summary>
    void ResetLate() => _testLate = _testFollow && !_testLated;

    /// <summary>Self-test, at the head hit (TestNoFollow): the slow win's bot has 1 HP left (the next hit kills it), and
    /// the bot playing me lives through the wait. True if this is the slow win.</summary>
    bool TestLateHit(CCSPlayerController? bot, CCSPlayerController? me)
    {
        if (!_testLate) return false;
        Set(bot, 1);
        Set(me, TestSprayHp);
        return true;
    }

    static void Set(CCSPlayerController? p, int hp)
    {
        if (p?.PlayerPawn.Value is not { } pawn) return;
        pawn.Health = hp;
        Utilities.SetStateChanged(pawn, "CBaseEntity", "m_iHealth");
    }

    /// <summary>The row's slow-win flag (in the follow row, self-test only).</summary>
    void LateRow(Dictionary<string, object?> row)
    {
        if (_d.Test) row["test_slow"] = _testLate;
    }
}
