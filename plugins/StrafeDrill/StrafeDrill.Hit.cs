// A bot he hit was not unseen (review 1797862536: spot 30 logged timeout_unseen with saw=false although he hit the
// bot for 32 damage, so idea 1797772856-3 gave that failed spot no weight and could have parked it, and idea
// 1797861631-0 could have called it "blocked"). The game's Spotted flag misses some bots he does see (spot 14 there:
// a 90 damage head hit, saw=false). Now his first damage on the bot marks it seen from the moment it appeared
// (_seenAt ??= _shownAt), so react_s is measured as before (from _shownAt when Spotted never fired, from Spotted when
// it did, before the hit), and a timeout with damage dealt is timeout_alive: bad, +2 weight, never unseen or blocked
// (StrafeDrill.Blocked.cs only looks at a timeout_unseen). Each rep row has "saw_by": "trace" (StrafeDrill.InSight.cs),
// "spotted", "hit" (seen only by his hit) or null (never seen). The HUD is unchanged.
using CounterStrikeSharp.API;

namespace StrafeDrill;

public sealed partial class StrafeDrill
{
    bool _hitSeen;  // this rep's bot was seen only by his hit on it

    void ResetHit()
    {
        _hitSeen = false;
        ResetInSight();
    }

    /// <summary>OnHurt, his damage on the bot: it was seen, from the moment it appeared if no trace was clear and Spotted never fired.</summary>
    void HitSeen()
    {
        _hitSeen |= _seenAt == null;
        _seenAt ??= _shownAt ?? Server.CurrentTime;
    }

    /// <summary>EndRep: a timeout he never saw the bot in and never hit it in is unseen; any other is alive.</summary>
    string Timeout() => _seenAt == null && _dmgDealt == 0 ? "timeout_unseen" : "timeout_alive";

    IEnumerable<KeyValuePair<string, object?>> HitRow() => new Dictionary<string, object?>
    {
        ["saw_by"] = _seenAt == null ? null : _hitSeen ? "hit" : _traceSeen ? "trace" : "spotted",
    };
}
