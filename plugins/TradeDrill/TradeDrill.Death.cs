// The mate dies to the killer, as in the match (kuhy, 2026-12-18: "can we make it so that mates
// die like they died in the actual match instead of suicide"). The plugin still drops him with a
// suicide at the cue, but only after the killer stands where he shot him from; this Pre hook then
// rewrites the death event before it goes out: the killfeed shows "killer [his gun] mate", with
// the headshot icon when the match's kill was one (coach.trades "headshot").
using CounterStrikeSharp.API.Core;

namespace TradeDrill;

public sealed partial class TradeDrill
{
    /// <summary>Set right before the cue's suicide, cleared by its death event (or the next rep's
    /// start): the next death of the mate is the killer's kill.</summary>
    bool _mateKill;

    /// <summary>The mate's death as the killfeed showed it: the killer's gun ("ak47"), or "suicide"
    /// if the rewrite missed; the rep row's "mate_feed".</summary>
    string? _mateFeed;

    void LoadDeath() => RegisterEventHandler<EventPlayerDeath>(OnMateDeath, HookMode.Pre);

    /// <summary>"ak47" for "weapon_ak47": the killfeed's weapon names have no prefix.</summary>
    public static string FeedWeapon(string classname) =>
        classname.StartsWith("weapon_") ? classname["weapon_".Length..] : classname;

    /// <summary>Drop the mate as the killer's kill (the killer already placed).</summary>
    void KillMate(CCSPlayerController mate)
    {
        _mateKill = true;
        mate.CommitSuicide(false, true);
    }

    HookResult OnMateDeath(EventPlayerDeath e, GameEventInfo info)
    {
        if (!_mateKill || !IsMate(e.Userid) || Killer() is not { } killer || Current is not { } s) return HookResult.Continue;
        _mateKill = false;
        e.Attacker = killer;
        e.Weapon = FeedWeapon(s.Killer.Weapon);
        e.Headshot = s.Headshot;
        _d.Trace($"mate killed by {killer.PlayerName} with {e.Weapon}{(s.Headshot ? " (headshot)" : "")}");
        return HookResult.Changed;
    }
}
