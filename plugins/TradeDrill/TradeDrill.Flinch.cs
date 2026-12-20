// Headshot flinch, idea 1797711430-4 (review 1797711430: 4 spot 1 losses, rows 489, 493, 891, 896, did 93 damage to
// the helmeted killer with the first shot and he died 0.04 to 0.14 s later; even a perfect 0.15 s follow-up could
// not land before the 0.4 s killer shot). Builds on the follow-up (TradeDrill.Follow.cs, idea 1797609176-5). His
// first hit that leaves the killer alive, when it is a head hit, makes the killer flinch: his weapon can't fire
// for FlinchS from that hit (m_nNextPrimaryAttackTick, as the self-test holds the bot playing him: the killer is
// the game's bot AI since bot_stop 0 and presses attack on its own, so the held weapon is the hold). A weapon that
// is already further out keeps its own time. The row says "flinch": true (else false) and "flinch_shot_s", the
// time from the hit to the killer's next shot (null: none), so the review sees what the flinch bought. No HUD
// line: he feels the killer shooting late. Self-test: the follow-up rep's first hit is told head (TestFollow).
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;

namespace TradeDrill;

public sealed partial class TradeDrill
{
    const float FlinchS = 0.2f;   // the killer's next shot is this late after a head hit that left him alive
    const int HeadGroup = 1;      // EventPlayerHurt's Hitgroup for the head

    bool _flinchSeen, _flinch;    // his first hit that left the killer alive came; it was a head hit
    float? _flinchAt, _flinchShot;  // that hit (game time), the killer's first shot after it

    void LoadFlinch()
    {
        RegisterEventHandler<EventPlayerHurt>(OnFlinchHurt);
        RegisterEventHandler<EventWeaponFire>(OnKillerFire);
    }

    /// <summary>A new rep (ResetLate): no hit yet.</summary>
    void ResetFlinch() => (_flinchSeen, _flinch, _flinchAt, _flinchShot) = (false, false, null, null);

    HookResult OnFlinchHurt(EventPlayerHurt e, GameEventInfo info)
    {
        if (_phase == Phase.Live && !_flinchSeen && e.Health > 0 && _d.IsMe(e.Attacker) && IsKiller(e.Userid))
        {
            _flinchSeen = true;
            if (Flinches(e.Hitgroup, _testFollow)) Flinch(e.Health);
        }
        return HookResult.Continue;
    }

    /// <summary>A head hit flinches him; the self-test's follow-up rep tells its hit head.</summary>
    public static bool Flinches(int group, bool testFollow) => group == HeadGroup || testFollow;

    /// <summary>The killer's weapon can't fire for FlinchS from now (never earlier than it could).</summary>
    void Flinch(int hp)
    {
        _flinch = true;
        _flinchAt = Server.CurrentTime;
        if (Killer()?.PlayerPawn.Value?.WeaponServices?.ActiveWeapon.Value is not { IsValid: true } w) return;
        w.NextPrimaryAttackTick = Math.Max(w.NextPrimaryAttackTick, Server.TickCount + (int)Math.Ceiling(FlinchS / Server.TickInterval));
        Utilities.SetStateChanged(w, "CBasePlayerWeapon", "m_nNextPrimaryAttackTick");
        _d.Trace($"flinch: head hit, the killer on {hp} HP can't fire for {FlinchS} s");
    }

    HookResult OnKillerFire(EventWeaponFire e, GameEventInfo info)
    {
        if (_phase == Phase.Live && _flinchAt != null && _flinchShot == null && IsKiller(e.Userid)) _flinchShot = Server.CurrentTime;
        return HookResult.Continue;
    }

    /// <summary>The row's flinch fields (FollowFields).</summary>
    Dictionary<string, object?> FlinchFields() => new()
    {
        ["flinch"] = _flinch, ["flinch_shot_s"] = FollowupS(_flinchAt, _flinchShot),
    };
}
