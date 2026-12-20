// PeekReplay: menu time doesn't burn reps (review 1797685314: frame 28.6 s shows the Esc menu and the
// scoreboard open over a rep on Upper Tunnel; two reps timed out at 12 s as timeout_afk, and he was away
// 31.7, 20.3 and 36.1 s). Idea 1797519465-1 only paused a rep BEFORE it was placed; one placed already
// ran on in the menu until its time was up. Now a rep placed and not yet seen by either of them (no first
// sight) is frozen when no key, no turn of his view and no shot comes for FreezeS, or the scoreboard is
// held: the bots stop, his weapons are held safe, and the rep waits (Waiting: HUD "PAUSED ...", it takes
// the spot line's place) for a movement key or a shot, then is Placed again from its start, the clock new.
// No row for the frozen rep (no timeout_afk, no try of the spot); the next row's "away"/"away_s" tell the
// pause. After first sight the rep is live: an absence there still ends it timeout_afk (Away.cs Timeout). Self-test: the first
// rep, where the bot playing me is away, freezes at FreezeS and is Placed again 1 s after.
using CounterStrikeSharp.API;


namespace PeekReplay;

public sealed partial class PeekReplay
{
    const float FreezeS = 2f;      // a placed rep, no first sight: no input this long (or the scoreboard held) freezes it

    /// <summary>Every tick: the pause's wait, or a rep that should freeze. True if no rep runs now.</summary>
    bool Paused(PlayerButtons keys, float now)
    {
        if (_phase == Phase.Wait) Waiting(keys, now);
        else if (_phase == Phase.Replay && !_seen && Away(now, FreezeS)) Freeze();
        return _phase is not (Phase.Replay or Phase.Fight);
    }

    void Freeze()
    {
        RepOver();  // PeekReplay.Safety.cs
        HideHint();
        if (_d.Test && _testAway == 0) _testAway = 1;
        _d.Trace("rep frozen before first sight: it is Placed again when he is back");
    }
}
