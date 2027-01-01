// No cue before his gun can fire, idea 1798832249-2 (review 1798832249: in lap 3 at Tunnel Stairs he had the knife
// out in the wait and got the P250 back about 0.3 s before TRADE!; the killer fired 0.44 s after the cue and he died
// without a shot). From the rep's clock to the cue, each tick: the knife (or nothing) in hand, or the gun's next
// attack tick less than GunLeadS behind the cue, moves the cue to at least GunLeadS after the gun can fire (as
// XhairReplay's GunReady). The equip's own draw at the rep's start counts too, so a moved cue takes this rep's
// random share of what is left of the 1-2.5 s (at least GunSpreadS): no one moment to learn. While he has it away
// (not the rep start's own switch, KnifeS) the wait says "Gun out". Held back GunCapS in all, the cue comes anyway.
// The row logs "gun_ready_s" (the gun able to fire -> the cue; null: none in hand at the cue), "gun_held_s" (how
// much later this put the cue) and "gun_out" (he had it away). coach.tradegun checks them.
using CounterStrikeSharp.API;

namespace TradeDrill;

public sealed partial class TradeDrill
{
    const float GunLeadS = 0.5f;    // the cue this long or more after his gun can fire
    const float GunSpreadS = 0.5f;  // a moved cue is drawn over at least this
    const float GunCapS = 5f;       // moved this far in all: the cue comes anyway (no gun at all would hang the rep)

    float _gunHeldS, _gunShare;     // how much later the cue; this rep's random share of the room for a moved cue
    double? _gunReadyS;             // row gun_ready_s
    bool _gunOut, _gunWasOut;       // he has it away now (the HUD's "Gun out"); ... at any time in this wait

    void ResetGun() =>
        (_gunHeldS, _gunReadyS, _gunOut, _gunWasOut, _gunShare) = (0f, null, false, false, (float)_rng.NextDouble());

    /// <summary>Server time the weapon in his hands can first fire (past: since then); null: the knife or nothing.</summary>
    float? GunReadyAt() =>
        _d.Me()?.PlayerPawn.Value?.WeaponServices?.ActiveWeapon.Value is { IsValid: true } w && !IsKnife(w.DesignerName)
            ? Server.CurrentTime + (w.NextPrimaryAttackTick - Server.TickCount) * Server.TickInterval
            : null;

    /// <summary>Wait, each tick, before the cue is due (Ready.cs WaitInput).</summary>
    void HoldForGun(float now)
    {
        if (_waiting) return;
        var ready = GunReadyAt();
        if (ready is null && now - _repStart > KnifeS) _gunOut = _gunWasOut = true;
        else if (ready <= now) _gunOut = false;
        var at = (ready ?? now) + GunLeadS;
        if (_cueAt < at && _gunHeldS < GunCapS)
        {
            var to = at + _gunShare * MathF.Max(GunSpreadS, _repStart + CueMax - at);
            _gunHeldS += to - _cueAt;
            _cueAt = to;
        }
        if (now < _cueAt) return;  // the cue is this tick:
        _gunReadyS = ready is { } r ? Math.Round(now - r, 2) : null;
        TestKnifeAtCue();  // Knife.cs
    }

    /// <summary>The rep row's gun fields (TradeDrill.cs EndRep).</summary>
    Dictionary<string, object?> GunRow() =>
        new() { ["gun_ready_s"] = _gunReadyS, ["gun_held_s"] = Math.Round(_gunHeldS, 2), ["gun_out"] = _gunWasOut };
}
