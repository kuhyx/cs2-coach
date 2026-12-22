// PeekReplay: a held CZ trigger is one tap, not two, idea 1797710335-4 (review 1797710335: tap_gap was 100 ms on
// nearly every CZ rep; the auto gun's second bullet, held not tapped, missed in 4 of 6 head-hit follow-ups, and
// 6- and 8-shot sprays at 350 u lost). With the CZ (his last shot's gun), a shot within HeldS of the head hit that
// left the bot alive (followup_s, PeekReplay.Follow.cs) is a held trigger, not the follow-up tap: every row logs
// "held_auto". A rep he dies in after it ends "held_auto", a loss (Loss, the hints and the jitter's losses in a row;
// no no_followup: the headline says it, "CZ: tap, don't hold"). A win after it is still "won" and counted (it
// clears the spot), but coach.peekpool does not count it clean: it rests no spot. HUD budget (CLAUDE.md): the
// loss's headline replaces "LOST", the win's replaces "WON, head first" ("WON, CZ: tap, don't hold"): no new line.
// Self-test: once the late and the no_followup reps were played, the next follow-up reps are held ones (any gun,
// TestHeldS): first a win (the bot has 1 HP after the head hit, the bot playing me has TestSprayHp), then a loss (at his
// second shot the bot playing me drops to 1 HP, dying TestHeldDieS later if no hit killed him); each is fired as it
// fires, ~0.1 s apart ("test_held"). The win is counted unless the spot was hinted or below Top (as any win).
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    const float HeldS = 0.12f;       // a CZ shot sooner than this after the head hit is the held trigger
    const float TestHeldS = 0.30f;   // self-test: the staged rep's limit (the bot playing me fires as its gun does)
    const float TestHeldDieS = 1f;   // self-test: the loss variant: no killer hit by then after the drop, he dies anyway
    const string HeldLoss = "held_auto";

    bool _testHeldRep, _testHeldWin;       // self-test: this rep is a staged held one; the win variant
    bool _testHeldWon, _testHeldLost;      // self-test: the win / the loss variant ended held, as won / held_auto
    bool _heldDropped;                     // self-test: the loss variant's second shot has dropped me to 1 HP

    /// <summary>A new rep (ResetFollow): whether the self-test stages it as a held one, and which.</summary>
    void ResetHeld()
    {
        _heldDropped = false;
        _testHeldRep = _testFollow && _testLated && _testFollowed && !(_testHeldWon && _testHeldLost);
        _testHeldWin = _testHeldRep && !_testHeldWon;
    }

    /// <summary>Both staged held reps were played: the follow-up staging is over (ResetFollow).</summary>
    bool HeldStaged => _testHeldWon && _testHeldLost;

    /// <summary>His shots after the head hit were the held CZ trigger: the first came within HeldS of it.</summary>
    bool HeldAuto => (_testHeldRep || _gun == "cz75a") && FollowupS(_headAt, _shotAt) is { } f && f <= (_testHeldRep ? TestHeldS : HeldS);

    /// <summary>He died (Lost): "held_auto" if he held the trigger after his head hit, else null.</summary>
    string? HeldLost()
    {
        if (!HeldAuto) return null;
        _d.Trace($"held trigger: the second bullet {FollowupS(_headAt, _shotAt):0.00} s after the head hit is no tap");
        return HeldLoss;
    }

    /// <summary>Self-test, at the head hit (TestNoFollow): a held rep's bot has 1 HP (win) and I live through it. True if held.</summary>
    bool TestHeldHit(CCSPlayerController? bot, CCSPlayerController? me)
    {
        if (!_testHeldRep) return false;
        Set(me, TestSprayHp);
        if (_testHeldWin) Set(bot, 1);
        _d.Trace($"self-test: head hit, held {(_testHeldWin ? "win" : "loss")}: the bot playing me fires as it does");
        return true;
    }

    /// <summary>His shot (ShotEnds): the loss variant's first shot after the head hit drops me to 1 HP, the bot's next hit
    /// kills; none within TestHeldDieS (e2e 3adef09: a leashed MAG-7 killer never hit, timeout_hit), he dies anyway.</summary>
    void HeldShot(CCSPlayerController me, float now)
    {
        if (!_testHeldRep || _testHeldWin || _heldDropped || _headAt is not { } h || now <= h) return;
        _heldDropped = true;
        Set(me, 1);
        var rep = _repStart;
        AddTimer(TestHeldDieS, () =>
        {
            if (rep != _repStart || _phase is not (Phase.Replay or Phase.Fight) || !me.IsValid || !me.PawnIsAlive) return;
            _d.Trace($"self-test: held loss, no killer hit in {TestHeldDieS} s: he dies");
            me.PlayerPawn.Value?.CommitSuicide(false, true);
        });
    }

    /// <summary>Self-test: the staged held win is told counter-strafed on a swing spot (Swing.cs), so it stays a counted "won".</summary>
    bool TestHeldCounter => _testHeldWin;

    /// <summary>The flash's headline for a win after a held trigger (Told), null otherwise.</summary>
    string? HeldWon(string result) => result == "won" && HeldAuto ? "WON, CZ: tap, don't hold" : null;

    /// <summary>Self-test, a rep's end: a staged held rep was played only if it ended as staged, else the next one is it again
    /// (e2e, 2026-12-22: the held win ended timeout_hit, was ticked off, and no held win was ever played).</summary>
    void TestHeldEnd(string result)
    {
        if (!_testHeldRep || !HeldAuto) return;
        _testHeldWon |= _testHeldWin && result == "won";
        _testHeldLost |= !_testHeldWin && result == HeldLoss;
    }

    /// <summary>The row's held fields (FollowRow).</summary>
    void HeldRow(Dictionary<string, object?> row)
    {
        var held = HeldAuto;
        row["held_auto"] = held;
        if (_d.Test) row["test_held"] = _testHeldRep;
    }
}
