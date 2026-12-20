// PeekReplay: near-miss stop feedback on a lost pistol rep, idea 1797710335-2 (NearMiss.cs, coach.peeknear).
// HUD budget: no new line or flash. A "lost" or "spray_miss" rep with a pistol whose first shot came with no key
// held, at half the limit or more, says it in its own headline in place of the bare "LOST" / "BURST 2-3, then
// reset": "LOST: 58 u/s, 52 ms after letting go: wait for the stop" ("NO HIT: ..." on a spray_miss), and the flash's
// stop line ("first shot at 58 u/s: released") that said the same is dropped. Priority in Told: after the
// no-shot headline (CameTold: it has no shot) and before the height bias (BiasTold): this rep's own cause
// beats the spot's average.
namespace PeekReplay;

public sealed partial class PeekReplay
{
    readonly NearMiss _near = new();
    bool _nearShown;  // the headline of this rep's flash is NearTold's

    /// <summary>The headline of a lost or spray_miss pistol rep that was still slowing at its first shot (Told).</summary>
    string? NearTold(string result)
    {
        var text = (result is "lost" or SprayMiss) && Current is { } s && IsPistol(s.Me.Weapon.Replace("weapon_", "")) ? _near.Text() : null;
        _nearShown = text != null;
        return text == null ? null : (result == "lost" ? "LOST: " : "NO HIT: ") + text;
    }

    /// <summary>His first shot (FirstShot, once a rep).</summary>
    void NearShot(float now)
    {
        if (_first.Speed is { } v) _near.Fire(v, _first.Limit, now);
    }

    /// <summary>The row's near-miss fields.</summary>
    Dictionary<string, object?> NearRow() => _near.Row();
}
